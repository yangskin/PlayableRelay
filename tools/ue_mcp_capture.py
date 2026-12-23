"""Capture a bound UE 5.9 viewport through UEEditorMCP and verify the resulting media."""
import argparse
import asyncio
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_mcp_client import call, connect
import ue_project_state as development
import ue_play_checks as checks
import ue_game_entry as entry
from project_mcp_session import extended_path


class CaptureError(RuntimeError):
    def __init__(self, code, detail):
        super().__init__(str(detail))
        self.code = code


def require(condition, code, detail):
    if not condition:
        raise CaptureError(code, detail)


def utc():
    return datetime.now(timezone.utc).isoformat()


def values(obj, name):
    """Read a named field regardless of the native tool's return-value envelope."""
    if isinstance(obj, list):
        for item in obj:
            yield from values(item,name)
    elif isinstance(obj, dict):
        for key,item in obj.items():
            if key.casefold() == name.casefold():
                yield item
            elif isinstance(item,(dict,list)):
                yield from values(item,name)


def one(obj, name):
    found = list(values(obj,name))
    require(len(found) == 1,'native_result_invalid',f'Expected one {name}, observed {len(found)}.')
    return found[0]


async def action(session, name, params, *, images=None):
    response = await call(session,'ue_actions_run',{'action_id':name,'params':params},images=images)
    require(response.get('success'),response.get('error_type') or response.get('error','mcp_action_failed'),
            response.get('error',response))
    return response


async def native(session, name, args, run_id, *, images=None):
    params = {'arguments':args}
    if run_id:
        params['_evidence_id'] = run_id
    result = await action(session,name,params)
    job = result['jobId']
    until = time.monotonic() + 90
    while result.get('state') == 'pending' and time.monotonic() < until:
        await asyncio.sleep(0.04 if name == 'capture.frame' else 0.15)
        result = await action(session,'capture.poll',{'jobId':job},images=images)
    if result.get('state') == 'pending':
        raise CaptureError('native_capture_pending',f'Poll {job} in the current editor to recover its eventual result.')
    try:
        require(result.get('state') == 'completed','native_capture_failed',result.get('nativeError',result.get('state')))
        if 'nativeResult' in result:
            return result['nativeResult']
        return json.loads(result['nativeResultText'])
    finally:
        await action(session,'capture.release',{'jobId':job})


def save_png(result, destination, images):
    img = one(result,'image')
    require(one(img,'mimeType') == 'image/png','invalid_image','The engine did not return PNG.')
    if 'contentIndex' in img:
        index = img['contentIndex']
        require(isinstance(index,int) and 0<=index<len(images) and images[index].mimeType=='image/png',
                'invalid_image','Missing MCP PNG image block.')
        encoded = images[index].data
    else:
        encoded = one(img,'data')
    data = base64.b64decode(encoded,validate=True)
    require(len(data)>24 and data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16]==b'IHDR','invalid_image','Invalid PNG header.')
    width,height = struct.unpack('>II',data[16:24])
    require(min(width,height)>0,'invalid_image','Empty viewport image.')
    destination.write_bytes(data)
    return {'file':destination.name,'sha256':sha256(data).hexdigest(),'width':width,'height':height}


def media(command, directory, error='media_decode_failed'):
    proc = subprocess.run(command, cwd=directory, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    require(proc.returncode == 0,error,proc.stderr[-1000:].decode(errors='replace'))
    return proc.stdout


def verify_video(opts, run, video, samples):
    info = json.loads(media([opts.ffprobe,'-v','error','-select_streams','v:0','-count_frames','-show_frames','-show_entries',
                             'stream=codec_name,width,height,nb_read_frames:frame=best_effort_timestamp_time:format=duration',
                             '-of','json',video.name], video.parent))
    stream = info['streams'][0]
    frames = int(stream['nb_read_frames'])
    duration = float(info['format']['duration'])
    pts = [float(frame['best_effort_timestamp_time']) for frame in info['frames']]
    require(len(pts)==len(samples) and frames==len(samples),'video_incomplete','Decoded count differs from captured PNG count.')
    require(pts and duration>=pts[-1],'video_incomplete','The container ends before the final viewport frame.')
    drift = max(abs(t-(frame['requestSeconds']-samples[0]['requestSeconds'])) for t,frame in zip(pts,samples))
    require(drift<=0.002,'video_timing_mismatch','Video timestamps differ from the sampled frame times.')
    raw = media([opts.ffmpeg,'-v','error','-i',video.name,'-an','-vf','scale=64:36',
                 '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'], video.parent)
    stride = 64*36*3
    require(frames>=3 and duration>0 and len(raw)==frames*stride,'video_incomplete','Invalid decoded frame count or duration.')
    # Exclude top/bottom HUD bands when checking visible scene content and pixel changes.
    regions = [raw[i+stride//4:i+3*stride//4] for i in range(0,len(raw),stride)]
    require(any(max(region)-min(region)>24 for region in regions),'scene_blank','The decoded scene lacks visible contrast.')
    changes = [sum(abs(x-y)>12 for x,y in zip(regions[0],region)) for region in regions[1:]]
    keys = []
    for name,i in [('first',0),('middle',frames//2),('last',frames-1)]:
        target = run/(name+'.png')
        png = media([opts.ffmpeg,'-v','error','-i',video.name,'-vf',f'select=eq(n\\,{i})',
                     '-frames:v','1','-c:v','png','-f','image2pipe','-'], video.parent)
        target.write_bytes(png)
        keys.append({'file':target.name,'frame':i,'sha256':sha256(target.read_bytes()).hexdigest()})
    return {'codec':stream['codec_name'],'width':stream['width'],'height':stream['height'],'frames':frames,
            'durationSeconds':duration,'maxFrameTimingErrorSeconds':round(drift,6),'changedSceneChannels':max(changes),
            'visual':checks.visual(regions), 'scenePixelChangesObserved':max(changes)>0,'keyframes':keys}


def read_sequence(opts):
    request = json.loads(extended_path(opts.args_file).read_text(encoding='utf-8-sig')) if opts.args_file else {}
    opts.spec = None
    opts.observe = None
    opts.expected_mode = None
    opts.check_start = isinstance(request,dict) and request.get('checkStart') is True
    if opts.check_start:
        require(opts.action=='capture-gameplay' and opts.map and set(request)<={'checkStart','gameMode','leaveOpen'}
                and (request.get('gameMode') is None or isinstance(request['gameMode'],str))
                and type(request.get('leaveOpen',False)) is bool,'invalid_request','Invalid startup check.')
        opts.expected_mode = request.get('gameMode')
        opts.leave_open = request.get('leaveOpen',False)
        request = {}
    if isinstance(request,dict) and 'scenario' in request:
        require(set(request) <= {'scenario','route'} and opts.action=='capture-gameplay','invalid_request','Invalid play request')
        opts.scenario = request['scenario']
        opts.spec,opts.scenario_hash = checks.load(opts.project, opts.scenario)
        opts.duration = opts.spec['duration']
        opts.fps = opts.spec.get('frameRate',4)
        choices = [opts.spec['inputs'], *opts.spec.get('explore',[])]
        opts.route = request.get('route',0)
        require(type(opts.route) is int and 0 <= opts.route < len(choices),'invalid_request','Unknown route.')
        request = {'inputs':choices[opts.route], 'logCategories':[opts.spec['category']]}
    if not opts.check_start and isinstance(request,dict):
        options = opts.spec or request
        opts.observe = options.get('observe')
        opts.expected_mode = options.get('gameMode')
        if 'observe' in options:
            require(opts.action=='capture-gameplay','invalid_request','Observe only in PIE.')
            checks.observation(opts.observe)
        if opts.expected_mode is not None:
            require(isinstance(opts.expected_mode,str) and opts.expected_mode.startswith('/'),
                    'invalid_request','Use the full game mode class path.')
    require(isinstance(request,dict) and not (request.keys()-{'inputs','logCategories','expectedLogEvents','observe','gameMode','reloadKey'}),'invalid_request','Expected a capture input sequence.')
    inputs = request.get('inputs',[])
    categories = request.get('logCategories',[])
    require(isinstance(inputs,list) and len(inputs)<=48 and isinstance(categories,list) and len(categories)<=8,
            'invalid_request','Invalid input sequence or category list.')
    last = -1
    for step in inputs:
        require(isinstance(step,dict) and set(step)=={'at','key','event'} and type(step['at']) in (int,float)
                and last<=step['at']<opts.duration and step['at']>=0 and isinstance(step['key'],str)
                and step['event'] in ('press','release'),'invalid_request','Expected ordered timed PIE key press/release entries.')
        last = step['at']
    opts.reload_key = (opts.spec or request).get('reloadKey')
    if opts.reload_key is not None:
        require(isinstance(opts.reload_key, str) and opts.reload_key and
                any(i['event']=='press' and i['key']==opts.reload_key for i in inputs),
                'invalid_request','reloadKey must match a scheduled press for a world reload.')
    require(all(isinstance(c,str) and c.isidentifier() for c in categories),'invalid_request','Invalid UE log category.')
    expected = request.get('expectedLogEvents',[])
    require(isinstance(expected,list) and len(expected)<=32 and all(
        isinstance(event,dict) and set(event)=={'category','contains'} and event['category'] in categories
        and isinstance(event['contains'],str) and 0<len(event['contains'])<=256 for event in expected),
        'invalid_request','Expected ordered messages with category and contains in the requested log categories.')
    if opts.spec:
        held = set()
        for step in inputs:
            key = step['key']
            require(key.isidentifier() and not key.startswith('Mouse') and
                    ((key in held) == (step['event']=='release')),
                    'unsupported_input','Use balanced keyboard presses. Physical mouse deltas are unverified.')
            if step['event']=='press':
                held.add(key)
            else:
                held.remove(key)
        require(not held,'unsupported_input','Release every key.')
    return inputs,list(dict.fromkeys(['LogMCP',*categories])),expected


async def collect_logs(session, evidence):
    # The engine retains a bounded ring. Sample during the run, before earlier events expire.
    for category, rows in evidence.items():
        logs = await action(session,'editor.get_logs',{'category':category,'count':300})
        for row in logs.get('lines',[]):
            rows[(row['timestamp'],row.get('category'),row.get('verbosity'),row.get('message'))] = row


def check_expected_events(events, expected):
    position = 0
    for item in expected:
        while position<len(events):
            row = events[position]
            position += 1
            if row.get('category')==item['category'] and item['contains'] in row.get('message',''):
                break
        else:
            raise CaptureError('expected_log_event_missing',f"Missing ordered {item['category']} message containing {item['contains']!r}.")



def encode_frames(opts, run, frames):
    for index, frame in enumerate(frames):
        require(frame['file'] == f'frames/{index:05}.png', 'invalid_frame_sequence',
                'The captured frame index must contain consecutive engine PNG names.')
    # Win32 CreateProcess limits the child's working directory even when Python
    # can access these files through extended paths.
    if os.name == 'nt' and len(str(run)) >= 240:
        with TemporaryDirectory(prefix='relay-video-') as temporary:
            local = Path(temporary)
            (local / 'frames').mkdir()
            for frame in frames:
                src, dest = run / frame['file'], local / frame['file']
                try:
                    os.link(src, dest)
                except OSError:
                    shutil.copyfile(src, dest)
            result = encode_in_directory(opts, local, frames)
            for name in ('frames.ffconcat', result['file'], *(key['file'] for key in result['keyframes'])):
                shutil.copyfile(local / name, run / name)
            return result
    return encode_in_directory(opts, run, frames)


def encode_in_directory(opts, run, frames):
    lines = ['ffconcat version 1.0']
    for index, frame in enumerate(frames):
        lines.extend([f"file '{frame['file']}'", 'option framerate 1000'])
        if index+1 < len(frames):
            elapsed = frames[index+1]['requestSeconds'] - frame['requestSeconds']
            lines.append(f'duration {elapsed:.6f}')
    manifest = run/'frames.ffconcat'
    manifest.write_text('\n'.join(lines)+'\n', encoding='ascii')
    video = run/'video.mp4'
    # Resolve the concat manifest and its relative frame names from the same directory.
    # A Win32 extended path in -i is parsed as a URL by FFmpeg's concat demuxer.
    media([opts.ffmpeg,'-v','error','-f','concat','-safe','0','-i',manifest.name,
           '-fps_mode','vfr','-enc_time_base','1/1000','-c:v','libx264','-bf','0','-crf','16','-pix_fmt','yuv420p',
           '-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-movflags','+faststart',video.name], run, 'media_encode_failed')
    result = verify_video(opts,run,video,frames)
    return {'file':video.name,'sha256':sha256(video.read_bytes()).hexdigest(),**result}


START = 'EditorToolset.EditorAppToolset.StartPIE'
STOP = 'EditorToolset.EditorAppToolset.StopPIE'


async def ready_world(session, record):
    until = time.monotonic()+30
    while time.monotonic()<until:
        listing = await native(session,'capture.worlds',{},record['runId'])
        worlds = [row for row in world_entries(listing) if row.get('worldType')=='PIE']
        require(len(worlds)<=1, 'ambiguous_pie', 'Choose a single player PIE session.')
        if worlds and worlds[0].get('canCapture',worlds[0].get('bCanCapture')):
            return worlds[0]
        await asyncio.sleep(.08)
    raise CaptureError('pie_world_unavailable','No single capturable PIE world.')


async def sample_entry(session, opts, record):
    # Epic world discovery has no atomic world -> controller -> possessed Pawn query.
    schema = await call(session,'ue_actions_schema',{'action_id':'editor.get_pie_runtime'})
    require(schema.get('success'),'runtime_probe_missing','Update the bound runtime and its editor plugin.')
    until = time.monotonic()+5
    first = None
    while True:
        sample = await action(session,'editor.get_pie_runtime',{})
        sample = sample.get('data',sample)
        result = entry.evaluate(opts.project,record['editorPid'],record['map'],sample,getattr(opts,'expected_mode',None))
        record['entry'] = result
        problems = result['issues']
        require('identity_changed' not in problems and 'wrong_pie_world' not in problems,
                'pie_identity_changed','The observed PIE world or project changed.')
        if not (opts.check_start or opts.spec or opts.observe or opts.expected_mode):
            return
        if first is None:
            first = sample
        require(first['world']==sample['world'],'pie_identity_changed','PIE changed during startup.')
        if sample['seconds']>first['seconds'] and (result['ready'] or not
                set(problems).intersection(('play_not_begun','no_local_controller','no_possessed_pawn'))):
            break
        if time.monotonic()>=until:
            if sample['seconds']<=first['seconds']:
                problems.append('clock_not_advancing')
                result['ready'] = False
            break
        await asyncio.sleep(.15)
    result['elapsedGameSeconds'] = sample['seconds']-first['seconds']


async def reload_sample(session, project, pid):
    # A repeated package path or a rewound clock cannot identify a new player.
    result = await action(session, 'editor.get_pie_runtime', {})
    sample = result.get('data', result)
    require(sample.get('pid') == pid and Path(sample.get('project','')).resolve() == project,
            'pie_identity_changed', 'Check the bound PIE project and PID.')
    require(sample.get('worldGeneration'), 'reload_unconfirmed', 'Update the bound plugin to observe PIE generations.')
    return sample


async def record_game(session, opts, run, record, world, inputs, evidence):
    directory = run/'frames'
    directory.mkdir()
    start = time.monotonic()
    deadline = start+opts.duration
    frames = []
    events = []
    held = set()
    next_input = 0
    next_frame = start
    last_marker = start-2
    next_log = start+0.6
    next_pose = start
    record['inputs'] = events
    record['reloads'] = []
    clock = None
    last_ack = start
    game_elapsed = 0
    reload_pending = False
    record['clockConfirmed'] = False
    try:
        while time.monotonic()<deadline or next_input<len(inputs) or reload_pending:
            now = time.monotonic()
            elapsed = game_elapsed + (now-last_ack) if clock is not None else now-start
            if frames and next_input<len(inputs) and elapsed>=inputs[next_input]['at'] and not reload_pending:
                require(now < deadline+2, 'input_deadline','Input deadline missed. Review timing.')
                step = inputs[next_input]
                next_input += 1
                restart = step['event']=='press' and step['key']==getattr(opts,'reload_key',None)
                if restart:
                    previous = await reload_sample(session, opts.project, record['editorPid'])
                if step['event']=='press':
                    held.add(step['key'])
                reply = await action(session,'editor.send_pie_key',{'key':step['key'],'event':step['event'],'_evidence_id':record['runId']})
                events.append({'secondsFromStartAck':round(time.monotonic()-start,3),'key':step['key'],
                               'event':step['event'],'handled':reply.get('handled'),'world':reply.get('world')})
                events[-1].update(gameSeconds=round(elapsed,3), scheduled=step['at'])
                if step['event']=='release':
                    held.discard(step['key'])
                elif restart:
                    # A map transition can reuse the same path. Never repeat the press.
                    reload_pending = True
                    await asyncio.sleep(.25)
                    next_frame = time.monotonic()
                continue
            require(now < deadline+2, 'input_deadline','No current world clock for pending inputs.')
            if now>=next_log and not reload_pending:
                await collect_logs(session,evidence)
                next_log = now+0.8
                continue
            if (now<deadline or reload_pending) and now>=next_frame:
                if frames and (reload_pending or inputs or getattr(opts,'observe',None)):
                    world = (await ready_world(session, record))['world']
                    now = time.monotonic()
                if reload_pending:
                    replacement = await reload_sample(session, opts.project, record['editorPid'])
                    if (replacement['worldGeneration'] == previous['worldGeneration'] or not replacement.get('pawn')
                            or not all(replacement.get(k) is True for k in ('local','begun','possessed'))):
                        require(time.monotonic()-start-events[-1]['secondsFromStartAck']<5,
                                'reload_unconfirmed','Confirm a new world and local player before sending more input.')
                        await asyncio.sleep(.08)
                        continue
                images = []
                evidence_id = record['runId'] if now-last_marker>=2 else None
                if evidence_id:
                    last_marker = now
                frame = await native(session,'capture.frame',{'world':world,'maxResolution':960},evidence_id,images=images)
                path = directory/f'{len(frames):05}.png'
                info = save_png(frame,path,images)
                if frames:
                    require((info['width'],info['height'])==(frames[0]['width'],frames[0]['height']),
                            'viewport_resized','Keep the PIE viewport at one size while recording.')
                stamp = frame.get('returnValue',{}).get('metadata',{}).get('worldTimeSeconds')
                if isinstance(stamp,(float,int)):
                    if clock is not None:
                        if not reload_pending and world == frames[-1]['world'] and stamp >= clock:
                            game_elapsed += stamp-clock
                            if stamp>clock:
                                record['clockConfirmed'] = True
                    clock = stamp
                    last_ack = time.monotonic()
                if reload_pending:
                    record['reloads'].append(dict(frame=len(frames), before=previous['seconds'], after=stamp,
                        previousGeneration=previous['worldGeneration'], worldGeneration=replacement['worldGeneration'],
                        playerReady=True, inputIndex=len(events)-1))
                    reload_pending = False
                info.update(world=world,worldTimeSeconds=stamp)
                frame_ack = time.monotonic()
                if getattr(opts,'observe',None) and now>=next_pose:
                    result = await action(session,'editor.get_pie_runtime',{'observe':opts.observe})
                    sample = result.get('data',result)
                    require(sample.get('pid')==record['editorPid'] and
                            Path(sample.get('project','')).resolve()==opts.project and sample.get('world'),
                            'pie_identity_changed','Check the captured PIE project and PID.')
                    pose = sample.get('pose') or {'issue':'observation_unavailable'}
                    if sample.get('worldGeneration'):
                        info['worldGeneration'] = sample['worldGeneration']
                    info['pose'] = dict(pose, world=sample['world'], seconds=sample['seconds'],
                                        frameOffset=sample['seconds']-stamp if isinstance(stamp,(float,int)) else None)
                    next_pose = now+.25
                frames.append({**info,'file':'frames/'+path.name,'requestSeconds':round(now-start,6),
                               'ackSeconds':round(frame_ack-start,6)})
                next_frame = now+1/opts.fps
                continue
            wake = next_frame
            if next_input<len(inputs) and not reload_pending:
                wake = min(wake,now+max(.01,inputs[next_input]['at']-elapsed))
            await asyncio.sleep(max(0,wake-time.monotonic()))
    finally:
        for key in held:
            await action(session,'editor.send_pie_key',{'key':key,'event':'release','_evidence_id':record['runId']})
    await native(session,'capture.worlds',{},record['runId'])
    require(len(frames)>=3,'insufficient_viewport_frames','Fewer than three PNGs were returned during capture.')
    record['inputs'] = events
    if getattr(opts,'observe',None):
        record['motion'] = checks.motion(frames)
        generations = [(i, f['worldGeneration']) for i,f in enumerate(frames) if f.get('worldGeneration')]
        record['worldChanges'] = [index for (_,before),(index,after) in zip(generations,generations[1:])
                                  if before != after]
    frame_times = run/'frames.json'
    frame_times.write_text(json.dumps(frames,indent=2),encoding='utf-8')
    record['frameSequence'] = {'file':frame_times.name,'sha256':sha256(frame_times.read_bytes()).hexdigest(),
        'sampleCount':len(frames),'requestedFps':opts.fps,'durationRequestedSeconds':opts.duration,
        'measuredFps':round((len(frames)-1)/(frames[-1]['requestSeconds']-frames[0]['requestSeconds']),3),
        'clock':'monotonic seconds from capture start; each image was collected between requestSeconds and ackSeconds'}
    record['gameViewportImage'] = min(frames,key=lambda frame:abs(frame['requestSeconds']-opts.duration/2))
    return frames


async def capture(opts, run, record):
    inputs,categories,expected = read_sequence(opts)
    if opts.observe or inputs:
        record['requestedInputs'] = inputs
    evidence = {category:{} for category in categories}
    record['acceptance'] = {'verdict':'inconclusive' if opts.spec else 'not_requested'}
    if opts.spec:
        record.update(scenario=opts.scenario, route=opts.route, profile=opts.spec['profile'],
                      routeCount=1+len(opts.spec.get('explore',[])))
        opts.map = opts.spec['map']
    require(2<=opts.duration<=90 and 1<=opts.fps<=30,'invalid_request','Use a duration of 2–90 seconds and 1–30 fps.')
    async with connect(opts.project) as session:
        identity = await action(session,'editor.get_project_identity',{})
        require(Path(identity['project_file']).resolve()==opts.project,'project_mismatch','Unexpected live project.')
        record['editorPid'] = identity['pid']
        record['engine'] = identity['engine_version']
        record['map'] = identity.get('editor_map')
        if opts.map:
            require(opts.map == record['map'],'map_mismatch','Open the requested map in the bound editor before capturing.')
        await action(session,'capture.schema',{})
        opened = False
        frames = []
        try:
            if opts.action=='capture-editor-viewport':
                images = []
                result = await native(session,'capture.editor_frame',{},record['runId'],images=images)
                record['image'] = save_png(result,run/'viewport.png',images)
                record['viewMetadata'] = {k:v for k,v in result.get('returnValue',{}).items() if k!='image'}
            else:
                state = await action(session,'editor.get_pie_state',{})
                if opts.check_start or opts.spec:
                    if state.get('state') and state['state']!='Stopped':
                        await checks.epic(action,session,identity['pid'],STOP,access='write')
                        await checks.epic(action,session,identity['pid'],STOP,{},'write')
                        until = time.monotonic()+25
                        while True:
                            state = await action(session,'editor.get_pie_state',{})
                            if state.get('state')=='Stopped':
                                break
                            require(time.monotonic()<until,'pie_stop_pending','Inspect the current editor.')
                            await asyncio.sleep(.2)
                        record['stoppedPreviousPIE'] = True
                    require(state.get('state')=='Stopped','pie_unknown','Check PIE state before saving.')
                    await call(session,'ue_actions_schema',{'action_id':'editor.checkpoint_packages'})
                    saved = await action(session,'editor.checkpoint_packages',{'expected_pid':identity['pid'],'map':record['map']})
                    saved = saved.get('data',saved)
                    require(saved.get('pid')==identity['pid'] and saved.get('map')==record['map'] and saved.get('clean'),
                            'save_unconfirmed','Inspect editor packages before fresh PIE.')
                    record['checkpoint'] = saved
                require(state.get('state')=='Stopped','active_pie','Preserve the existing session. Start a fresh run later.')
                if opts.check_start or (opts.observe and not opts.spec):
                    require(development.current(opts.project,identity['pid'])=='current',
                            'build_not_current','Verify the loaded build before starting PIE.')
                    if opts.check_start:
                        await checks.snapshot(action,session,record['map'])
                    record['build'] = development.read(opts.project,'build')['id']
                    record['assets'] = development.fingerprint(opts.project,True)
                for tool in (START,STOP):
                    await checks.epic(action,session,identity['pid'],tool,access='write')
                if opts.spec:
                    await checks.verify_scope(action,session,opts,record,'before')
                await native(session,'capture.worlds',{},record['runId'])
                state = await action(session,'editor.get_pie_state',{})
                require(state.get('state')=='Stopped','active_pie','Concurrent session detected.')
                await checks.epic(action,session,identity['pid'],START,{'options':{
                    'bSimulate':False,'playMode':'PlayMode_InEditorFloating','warmupSeconds':0}},'write')
                opened = True
                record['world'] = await ready_world(session,record)
                await sample_entry(session,opts,record)
                if opts.check_start:
                    images = []
                    frame = await native(session,'capture.frame',{'world':record['world']['world'],'maxResolution':960},
                                         record['runId'],images=images)
                    record['image'] = save_png(frame,run/'startup.png',images)
                    require(record['entry']['ready'],'game_entry_mismatch',', '.join(record['entry']['issues']))
                else:
                    if opts.spec or opts.observe or opts.expected_mode:
                        require(record['entry']['ready'],'game_entry_mismatch',', '.join(record['entry']['issues']))
                    frames = await record_game(session,opts,run,record,record['world']['world'],inputs,evidence)
        finally:
            primary_error = sys.exc_info()[1]
            try:
                await collect_logs(session,evidence)
                markers = sorted((row for row in evidence['LogMCP'].values() if 'UE_EVIDENCE '+record['runId']+' ' in row.get('message','')),
                                 key=lambda row:row['timestamp'])
                require(len(markers)>=2,'evidence_log_incomplete','The engine returned insufficient same-run markers.')
                first,last = markers[0]['timestamp'],markers[-1]['timestamp']
                events = sorted((r for c in categories if c!='LogMCP' for r in evidence[c].values() if first<=r['timestamp']<=last),
                                key=lambda row:row['timestamp'])
                timeline = {'clock':'UE platform seconds','firstMarker':first,'lastMarker':last,'markers':markers,'events':events}
                if frames:
                    anchor = next((m for m in markers if m['message'].endswith('begin native_capture_frame')),None)
                    require(anchor is not None,'evidence_log_incomplete','Missing the first viewport frame marker.')
                    timeline['firstFrameClock'] = {'engineBegin':anchor['timestamp'],'hostRequest':frames[0]['requestSeconds'],
                                                   'hostAck':frames[0]['ackSeconds']}
                    for row in events:
                        row['secondsFromFirstFrameRequestEstimate'] = round(row['timestamp']-anchor['timestamp'],3)
                out = run/'timeline.json'
                out.write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf-8')
                record['timeline'] = {'file':out.name,'sha256':sha256(out.read_bytes()).hexdigest(),'observedEvents':len(timeline['events'])}
            except Exception as log_error:
                if primary_error is None:
                    raise
                record['logError'] = str(log_error)
            finally:
                if opened and not (opts.check_start and opts.leave_open and primary_error is None and sys.exc_info()[1] is None):
                    try:
                        live = await action(session,'editor.get_project_identity',{})
                        require(live.get('pid')==identity['pid'],'editor_changed','Do not stop another process.')
                        record['pieStop'] = await checks.epic(action,session,identity['pid'],STOP,{},'write')
                        until = time.monotonic()+20
                        while (await action(session,'editor.get_pie_state',{})).get('state') != 'Stopped':
                            require(time.monotonic()<until,'pie_stop_pending','Check the existing PIE.')
                            await asyncio.sleep(.2)
                    except Exception as stop_error:
                        record['pieStopError'] = str(stop_error)
                        if primary_error is None:
                            raise

        if opts.spec:
            await checks.verify_scope(action,session,opts,record,'after')
        if opts.check_start or (opts.observe and not opts.spec):
            require(development.current(opts.project,record['editorPid'])=='current' and
                    development.read(opts.project,'build')['id']==record['build'] and
                    development.fingerprint(opts.project,True)==record['assets'],
                    'entry_changed','The build, editor or saved game inputs changed during startup.')
    if frames:
        record['video'] = encode_frames(opts,run,frames)
    record['capture'] = 'passed'
    check_expected_events(events,expected)
    if opts.spec:
        checks.compare(opts.project,opts.spec,record)
        record['acceptance'] = checks.assess(opts.spec,events,record)


def world_entries(node):
    if isinstance(node,list):
        for entry in node:
            yield from world_entries(entry)
    elif isinstance(node,dict):
        if 'worldType' in node:
            yield node
        else:
            for value in node.values():
                yield from world_entries(value)


def capture_recovery(code, record, *, pending=False):
    if pending:
        return 'Check the original operationId in project.development_status. Do not replay uncertain actions.'
    if code == 'active_pie':
        return 'Inspect the active PIE first. Plain capture needs stopped PIE. Preserve other sessions.'
    if code == 'scene_blank':
        return 'Check the original frames and viewport. Review input and motion separately. Visual feedback is unverified.'
    if code == 'native_capture_failed':
        if record.get('requestedInputs') and not record.get('inputs'):
            return 'No input acknowledged. Inspect the viewport and original run before drawing control conclusions.'
        return 'Check the drawable viewport and capture log. Verify which inputs ran before diagnosing controls.'
    if code == 'game_entry_mismatch':
        return 'Inspect entry issues, the active map, GameMode and possession before testing dependent behavior.'
    return 'Inspect the failed step and receipt. Continue independent work without replaying the failed action.'


def transition_summary(record):
    # A key may be polled in Tick even if the controller returned false.
    # Observed travel is not proof of causation, a reset, or a playable round.
    changes = record.get('worldChanges', [])
    observed = record.get('reloads', [])
    if record.get('reloadKey'):
        required = {i for i,e in enumerate(record.get('requestedInputs', []))
                    if e['key']==record['reloadKey'] and e['event']=='press'}
        ready = {e['inputIndex'] for e in observed if e.get('playerReady') and
                 e.get('previousGeneration') and e.get('worldGeneration') and
                 e['previousGeneration'] != e['worldGeneration']}
        return 'reload_confirmed' if required and required <= ready else 'reload_unconfirmed'
    return 'world_changed' if changes else 'reload_not_tracked'


def capture_result(opts, record, op):
    if record.get('requestedInputs'):
        if getattr(opts, 'reload_key', None):
            record['reloadKey'] = opts.reload_key
        record['worldTransition'] = transition_summary(record)
        events = record.get('inputs', [])
        record['inputSummary'] = dict(requested=len(record['requestedInputs']), acknowledged=len(events),
                                      handled=sum(e.get('handled') is True for e in events),
                                      unhandled=sum(e.get('handled') is False for e in events))
    verdict = record.get('acceptance',{}).get('verdict')
    reason = (record.get('error') or record.get('acceptance',{}).get('reason')
              or record.get('motion',{}).get('reason'))
    op.update(report=record['report'], capture=record.get('capture','not_completed'),
              entry=record.get('entry',{}).get('ready'), gameplay=verdict)
    if reason:
        op['reason'] = str(reason)[:100]
    if 'outcome' not in op:
        op['outcome'] = 'failed' if record['status']=='failed' or verdict in ('invalid','inconclusive','failed') else 'succeeded'
    scope = record.get('scope') or {k:record.get(k) for k in ('build','assets')}
    if not scope.get('build'):
        return
    facts = [scope, record.get('map'), record.get('route'), record.get('profile'),
             opts.expected_mode, opts.observe, opts.check_start]
    if not opts.spec and not opts.check_start:
        facts.append([opts.duration,opts.fps,record.get('requestedInputs'),record.get('reloadKey')])
    if record.get('entry',{}).get('issues'):
        op['issues'] = record['entry']['issues'][:4]
    op['scope'] = sha256(json.dumps(facts,sort_keys=True).encode()).hexdigest()
    recent = development.read(opts.project,'history').get('recent',[])
    last = next((r for r in reversed(recent) if r.get('scope')==op['scope']),{})
    if (reason and last.get('reason')==reason and op['outcome']!='unknown'
            and last.get('gameplay')==verdict and last.get('entry')==op['entry']
            and last.get('issues')==op.get('issues') and last.get('outcome')!='unknown'):
        op['repeat'] = dict(previous=last['id'], reason=reason,
                            next='Same gap. Compare prior evidence and investigate another cause or independent goal.')
        record['repeat'] = op['repeat']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['capture-editor-viewport','capture-gameplay'])
    parser.add_argument('--project',required=True,type=Path)
    parser.add_argument('--map',help='Require this already-open editor map.')
    parser.add_argument('--report-dir',type=Path)
    parser.add_argument('--duration',default=6,type=int)
    parser.add_argument('--fps',default=10,type=int)
    parser.add_argument('--args-file',type=Path)
    parser.add_argument('--ffmpeg')
    parser.add_argument('--ffprobe')
    opts=parser.parse_args()
    opts.project=opts.project.resolve(strict=True)
    run_id=uuid4().hex
    run=extended_path(opts.report_dir or opts.project.resolve().parent/'Saved/PlayableRelay/Captures')/run_id
    record={'schema':1,'provider':'ue-editor-mcp','source':'Epic SceneCaptureToolset','status':'failed',
            'action':opts.action,'runId':run_id,'startedUtc':utc(),'report':str(run/'receipt.json')}
    try:
        run.mkdir(parents=True)
        with development.operation(opts.project,'capture',run_id) as op:
            try:
                asyncio.run(capture(opts,run,record))
                record['status']='passed'
            except Exception as exc:
                while getattr(exc,'exceptions',None):
                    exc=exc.exceptions[0]
                if not isinstance(exc,(CaptureError,ValueError)):
                    raise
                code = getattr(exc,'code','validation_failed')
                if code in ('native_capture_pending','pie_stop_pending','save_unconfirmed') or record.get('pieStopError'):
                    op['outcome']='unknown'
                record.update(error=code,message=str(exc),
                              recovery=capture_recovery(code, record, pending=op.get('outcome')=='unknown'))
            finally:
                capture_result(opts,record,op)
                if getattr(opts,'check_start',False):
                    development.save(opts.project,'start', report=record['report'], status=record['status'],
                                     build=record.get('build'),assets=record.get('assets'),entry=record.get('entry'))
                if getattr(opts,'spec',None):
                    development.save(opts.project,'play',report=record['report'],name=opts.scenario,
                                     verdict=record.get('acceptance',{}).get('verdict','inconclusive'),
                                     **record.get('scope',{}))
    except Exception as exc:
        while getattr(exc,'exceptions',None):
            exc=exc.exceptions[0]
        code = getattr(exc, 'code', 'capture_failed')
        recovery = ('Inspect the captured PNGs, frames.json and the media diagnostic. Verify the pinned media '
                    'tools, a writable local TEMP directory and available disk space before retrying.'
                    if code in ('media_encode_failed', 'media_decode_failed') else
                    'Check the bound project, native capture schema, viewport, and matching run log. Do not replay an uncertain operation.')
        if getattr(opts,'check_start',False):
            recovery = 'Check the startup receipt, map, live classes and project.development_status before retrying entry.'
        record.update(error=code, message=str(exc), recovery=recovery)
    record['endedUtc']=utc()
    if run.is_dir():
        (run/'receipt.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=True))
    return 0 if record['status']=='passed' else 1


if __name__=='__main__':
    sys.exit(main())
