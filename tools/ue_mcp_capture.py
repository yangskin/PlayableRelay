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
            'scenePixelChangesObserved':max(changes)>0,'keyframes':keys}


def read_sequence(opts):
    request = json.loads(extended_path(opts.args_file).read_text(encoding='utf-8-sig')) if opts.args_file else {}
    require(isinstance(request,dict) and not (request.keys()-{'inputs','logCategories','expectedLogEvents'}),'invalid_request','Expected inputs, logCategories and/or expectedLogEvents.')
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
    require(all(isinstance(c,str) and c.isidentifier() for c in categories),'invalid_request','Invalid UE log category.')
    expected = request.get('expectedLogEvents',[])
    require(isinstance(expected,list) and len(expected)<=32 and all(
        isinstance(event,dict) and set(event)=={'category','contains'} and event['category'] in categories
        and isinstance(event['contains'],str) and 0<len(event['contains'])<=256 for event in expected),
        'invalid_request','Expected ordered messages with category and contains in the requested log categories.')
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
    next_log = start
    try:
        while time.monotonic()<deadline or next_input<len(inputs):
            now = time.monotonic()
            if next_input<len(inputs) and start+inputs[next_input]['at']<=now:
                step = inputs[next_input]
                next_input += 1
                reply = await action(session,'editor.send_pie_key',{'key':step['key'],'event':step['event'],'_evidence_id':record['runId']})
                events.append({'secondsFromStartAck':round(time.monotonic()-start,3),'key':step['key'],
                               'event':step['event'],'handled':reply.get('handled'),'world':reply.get('world')})
                if step['event']=='press':
                    held.add(step['key'])
                else:
                    held.discard(step['key'])
                continue
            if now>=next_log:
                await collect_logs(session,evidence)
                next_log = now+0.8
                continue
            if now<deadline and now>=next_frame:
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
                frames.append({**info,'file':'frames/'+path.name,'requestSeconds':round(now-start,6),
                               'ackSeconds':round(time.monotonic()-start,6)})
                next_frame = now+1/opts.fps
                continue
            wake = min(next_frame,deadline)
            if next_input<len(inputs):
                wake = min(wake,start+inputs[next_input]['at'])
            await asyncio.sleep(max(0,wake-time.monotonic()))
    finally:
        for key in held:
            await action(session,'editor.send_pie_key',{'key':key,'event':'release','_evidence_id':record['runId']})
    await native(session,'capture.worlds',{},record['runId'])
    require(len(frames)>=3,'insufficient_viewport_frames','Fewer than three PNGs were returned during capture.')
    record['inputs'] = events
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
    evidence = {category:{} for category in categories}
    require(2<=opts.duration<=90 and 1<=opts.fps<=30,'invalid_request','Use a duration of 2–90 seconds and 1–30 fps.')
    async with connect(opts.project) as session:
        identity = await action(session,'editor.get_project_identity',{})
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
                if state.get('state')=='Stopped':
                    await action(session,'editor.start_pie',{'mode':'SelectedViewport','_evidence_id':record['runId']})
                    opened = True
                until = time.monotonic()+45
                worlds = []
                while not worlds and time.monotonic()<until:
                    listing = await native(session,'capture.worlds',{},record['runId'])
                    worlds = [node for node in world_entries(listing) if node.get('worldType')=='PIE' and node.get('canCapture',node.get('bCanCapture'))]
                    if not worlds:
                        await asyncio.sleep(.3)
                require(len(worlds)==1,'pie_world_unavailable','Expected one renderable PIE world in the bound project.')
                record['world'] = worlds[0]
                frames = await record_game(session,opts,run,record,worlds[0]['world'],inputs,evidence)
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
                if opened:
                    try:
                        record['pieStop'] = await action(session,'editor.stop_pie',{})
                    except Exception as stop_error:
                        record['pieStopError'] = str(stop_error)
                        if primary_error is None:
                            raise

    if frames:
        record['video'] = encode_frames(opts,run,frames)
    check_expected_events(events,expected)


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
    run_id=uuid4().hex
    run=extended_path(opts.report_dir or opts.project.resolve().parent/'Saved/PlayableRelay/Captures')/run_id
    record={'schema':1,'provider':'ue-editor-mcp','source':'Epic SceneCaptureToolset','status':'failed',
            'action':opts.action,'runId':run_id,'startedUtc':utc(),'report':str(run/'receipt.json')}
    try:
        run.mkdir(parents=True)
        asyncio.run(capture(opts,run,record))
        record['status']='passed'
    except Exception as exc:
        while getattr(exc,'exceptions',None):
            exc=exc.exceptions[0]
        code = getattr(exc, 'code', 'capture_failed')
        recovery = ('Inspect the captured PNGs, frames.json and the media diagnostic. Verify the pinned media '
                    'tools, a writable local TEMP directory and available disk space before retrying.'
                    if code in ('media_encode_failed', 'media_decode_failed') else
                    'Check the bound project, native capture schema, viewport, and matching run log. Retry into a fresh run.')
        record.update(error=code, message=str(exc), recovery=recovery)
    record['endedUtc']=utc()
    if run.is_dir():
        (run/'receipt.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=True))
    return 0 if record['status']=='passed' else 1


if __name__=='__main__':
    sys.exit(main())
