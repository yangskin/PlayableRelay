"""Small, optional project-authored PIE scenarios. No commands or model callbacks."""
import hashlib
import json
import math
from pathlib import Path
import re

from ue_project_state import current, fingerprint, read


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load(project, name):
    need(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', name), 'Invalid scenario name')
    root = project.parent / 'Design/Playtests'
    path = root / (name + '.json')
    need(path.resolve().is_relative_to(project.parent.resolve()) and path.stat().st_size <= 32768,
         'Use a project scenario up to 32 KiB.')
    data = path.read_bytes()
    spec = json.loads(data.decode('utf-8-sig'))
    validate(spec)
    return spec, hashlib.sha256(data).hexdigest()


def fields(obj):
    return (isinstance(obj, dict) and 0 < len(obj) <= 32 and all(
        k.isidentifier() and len(k) <= 64 and
        (type(v) in (int, float) and math.isfinite(v) or type(v) is bool or isinstance(v,str) and len(v)<=128)
        for k,v in obj.items()))


def observation(value):
    need(isinstance(value,dict) and 'actor' in value and not set(value)-{'actor','component'}
         and all(isinstance(s,str) and 0<len(s.strip())<=128 for s in value.values()),
         'Observe one PIE actor and optionally one component by name')


def motion(frames):
    """Never infer object motion from pixels, wall time or a change of instance."""
    spans = []
    previous = None
    broken = None
    for frame in frames:
        if 'pose' not in frame:
            continue
        pose = frame['pose']
        if pose.get('issue'):
            broken = pose['issue']
            previous = None
            continue
        identity = tuple(pose.get(key) for key in ('generation','world','actor','target','pawn'))
        seconds = pose.get('seconds')
        if (not all(identity) or type(seconds) not in (float,int) or not math.isfinite(seconds)
                or type(pose.get('frameOffset')) not in (float,int) or abs(pose['frameOffset'])>.25
                or not all(isinstance(pose.get(k),list) and len(pose[k])==6 and
                           all(type(v) in (float,int) and math.isfinite(v) for v in pose[k])
                           for k in ('camera','object'))):
            broken = 'unaligned_sample'
            previous = None
            continue
        if not previous or identity!=last or seconds<previous['seconds']:
            spans.append(dict(samples=1, seconds=0, distance=0, yaw=0, cameraDistance=0, cameraYaw=0))
        elif seconds>previous['seconds']:
            span = spans[-1]
            span['samples'] += 1
            span['seconds'] += seconds-previous['seconds']
            for key,dist,turn in [('object','distance','yaw'),('camera','cameraDistance','cameraYaw')]:
                a,b = previous[key],pose[key]
                span[dist] += math.dist(a[:3],b[:3])
                step = (b[4]-a[4]+180)%360-180
                if abs(step)>=179.99:
                    broken = 'ambiguous_yaw'
                span[turn] += step
        else:
            continue
        previous,last = pose,identity
    valid = [s for s in spans if s['samples']>=3 and s['seconds']>=.25]
    for span in valid:
        span['yawPerSecond'] = span['yaw']/span['seconds']
        span.update({k:round(v,4) for k,v in span.items() if isinstance(v,float)})
    if broken or len(valid)!=1 or len(spans)!=1:
        return dict(status='inconclusive', reason=broken or ('instance_changed' if len(spans)>1 else 'insufficient_samples'),
                    segments=len(spans), observations=valid[:4])
    # A sampled pose, not the position at the instant an input was acknowledged.
    last_pose = dict(xyz=[round(n, 2) for n in previous['object'][:3]],
                     yaw=round(previous['object'][4], 2), cameraYaw=round(previous['camera'][4], 2),
                     seconds=round(previous['seconds'], 3))
    return dict(status='observed', lastSample=last_pose, **valid[0])


def validate(spec):
    keys = {'map','category','initial','always','steps','checks','profile','reloadKey','inputs','duration',
            'frameRate','baseline','routes','explore','observe','gameMode','motion'}
    need(isinstance(spec,dict) and not set(spec)-keys, 'Unexpected scenario field')
    if 'observe' in spec:
        observation(spec['observe'])
    if 'gameMode' in spec:
        need(isinstance(spec['gameMode'],str) and spec['gameMode'].startswith('/'),'Use a game mode class path')
    if 'motion' in spec:
        rules = spec['motion']
        need('observe' in spec and isinstance(rules,dict) and rules and
             not set(rules)-{'minDistance','minAbsYaw','maxCameraDistance','maxAbsCameraYaw'} and
             all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in rules.values()),
             'Use bounded motion checks with an observation')
    need(isinstance(spec.get('map'),str) and spec['map'].startswith('/Game/'), 'Require /Game map')
    need(isinstance(spec.get('category'), str) and spec['category'].isidentifier(), 'Require a game log category')
    need(spec.get('profile') in ('normal','assisted'), 'Specify normal or assisted')
    need(fields(spec.get('initial')) and fields(spec.get('always')), 'Specify initial and invariant values')
    steps = spec.get('steps')
    need(isinstance(steps,list) and 1 <= len(steps) <= 32 and all(fields(s) for s in steps),
         'Supply ordered state assertions')
    need(type(spec.get('duration')) is int and 2 <= spec['duration'] <= 90 and
         type(spec.get('frameRate',4)) is int and 1 <= spec.get('frameRate',4) <= 30, 'Invalid duration or frame rate')
    need(isinstance(spec.get('inputs'),list) and 1 <= len(spec['inputs']) <= 48, 'Provide normal player inputs')
    if 'reloadKey' in spec:
        need(isinstance(spec['reloadKey'],str) and spec['reloadKey'].isidentifier(), 'Invalid reload key')
    if 'baseline' in spec:
        need(re.fullmatch('[0-9a-f]{32}', spec['baseline']), 'Use a prior run ID')
    checks = spec.get('checks',[])
    need(isinstance(checks,list) and len(checks)<=16, 'At most 16 object checks')
    for check in checks:
        need(isinstance(check,dict) and set(check) in ({'blueprint','expect'},{'instance','expect'})
             and fields(check['expect']) and str(check.get('blueprint') or check.get('instance')).startswith('/Game/'),
             'Check a blueprint default or instance and its expected properties')
    if 'routes' in spec:
        need(isinstance(spec['routes'],list) and 1 <= len(spec['routes']) <= 32 and
             all(isinstance(k,str) and k.isidentifier() for k in spec['routes']), 'Use named checkpoints')
    if 'explore' in spec:
        pool = spec['explore']
        need(isinstance(pool,list) and 1 <= len(pool) <= 8 and all(
            isinstance(seq,list) and 1 <= len(seq) <= 48 for seq in pool), 'Bound exploration to eight input sequences')
        sequences = [spec['inputs'], *pool]
        need(all(seq not in sequences[:i] for i,seq in enumerate(sequences)), 'Each route must be distinct')


def matches(row, expected):
    return all(key in row and row[key] == value and
               (type(row[key]) is bool) == (type(value) is bool) for key,value in expected.items())


def assess(spec, events, record):
    """A successful recording is never evidence of an unobserved state."""
    states = []
    for event in events:
        if event.get('category') != spec['category']:
            continue
        message = event.get('message','')
        if not message.startswith('RelayState '):
            continue
        row = json.loads(message[len('RelayState '):])
        need(fields(row), 'Malformed RelayState sample')
        states.append(row)
    result = {'samples':len(states), 'verdict':'inconclusive', 'completed':0}
    if 'observe' in spec:
        sample = record.get('motion',{})
        if sample.get('status')!='observed':
            return dict(result,reason=sample.get('reason','observation_missing'))
        for key,value in spec.get('motion',{}).items():
            actual = {'minDistance':sample['distance'],'minAbsYaw':abs(sample['yaw']),
                      'maxCameraDistance':sample['cameraDistance'],'maxAbsCameraYaw':abs(sample['cameraYaw'])}[key]
            if actual<value if key.startswith('min') else actual>value:
                return dict(result,verdict='failed',reason=key,actual=actual)
    if not states or not matches(states[0], spec['initial']):
        return dict(result, reason='initial_state_missing_or_wrong')
    for state in states:
        if not matches(state, spec['always']):
            return dict(result, verdict='invalid', reason='rule_mismatch')
    if any(not check['ok'] for check in record.get('checks', [])):
        return dict(result, verdict='invalid', reason='property_mismatch')
    if not record.get('inputs') or not record.get('clockConfirmed'):
        return dict(result, reason='input_or_game_clock_unconfirmed')
    if 'reloadKey' in spec:
        presses = {i for i,e in enumerate(record['inputs'])
                   if e.get('key')==spec['reloadKey'] and e.get('event')=='press'}
        observed = {r.get('inputIndex') for r in record.get('reloads', [])
                    if r.get('playerReady') and r.get('previousGeneration') and r.get('worldGeneration')
                    and r['previousGeneration'] != r['worldGeneration']}
        if not presses or not presses.issubset(observed):
            return dict(result, reason='world_reload_unconfirmed')
    steps = spec['steps']
    for state in states[1:]:
        if result['completed'] < len(steps) and matches(state, steps[result['completed']]):
            result['completed'] += 1
    # Connectivity is observed through real checkpoint visits, never inferred from a mesh.
    missing = [k for k in spec.get('routes',[]) if not any(s.get('checkpoint') == k for s in states)]
    if missing:
        return dict(result, verdict='failed', reason='unvisited', missing=missing)
    if result['completed'] != len(steps):
        return dict(result, verdict='failed', reason='unmet_step', next=steps[result['completed']])
    if all(matches(states[0],step) for step in steps):
        return dict(result, verdict='inconclusive', reason='no_state_transition')
    return dict(result, verdict='passed' if spec['profile']=='normal' else 'assisted')


async def epic(action, session, pid, tool, params=None, access='read'):
    async def request(op, **args):
        reply = await action(session, 'project.native_'+op, args)
        need(reply.get('provider')=='epic-unreal-mcp' and reply.get('pid')==pid, 'Epic PID changed')
        return reply
    if params is None:
        found = await request('search', query=tool.split('.')[-1], limit=100)
        need(tool in {r['tool'] for r in found['tools']}, 'Missing '+tool)
        schema = (await request('schema',tool=tool))['schema']
        need(schema['annotations']['accessMode']==access, 'Unexpected native access')
        return
    answer = await request('call',tool=tool,access=access,arguments=params)
    need(answer.get('tool')==tool and answer.get('access')==access, 'Unexpected native response')
    return answer['nativeResult']


async def snapshot(action, session, level):
    # Native IsDirty on individual objects cannot enumerate all pending packages.
    result = await action(session, 'project.snapshot_asset_state', {'map':level, 'include_lights':True})
    need(result['receipt']['result'].get('dirty_packages')==[], 'Save or resolve outstanding edits before acceptance.')


async def verify_scope(action, session, opts, record, phase):
    spec = opts.spec
    pid = record['editorPid']
    ident = await action(session,'editor.get_project_identity',{})
    need(ident.get('pid')==pid and ident.get('editor_map')==spec['map'] and
         Path(ident['project_file']).resolve()==opts.project, 'Project, PID or map changed')
    need(current(opts.project, pid)=='current', 'Require a current project.build and matching loaded modules')
    await snapshot(action, session, spec['map'])
    stamp = {'build':read(opts.project,'build')['id'], 'assets':fingerprint(opts.project, True),
             'scenario':load(opts.project,opts.scenario)[1]}
    need(stamp['scenario']==opts.scenario_hash and stamp==record.setdefault('scope',stamp), 'Play inputs changed')
    for check in spec.get('checks',[]):
        ref = {'refPath':check.get('instance',check.get('blueprint'))}
        if 'blueprint' in check:
            tool = 'BlueprintToolsets.BlueprintToolset.GetDefaultObject'
            await epic(action,session,pid,tool)
            obj = await epic(action,session,pid,tool,{'blueprint':ref})
            ref = {'refPath':obj['returnValue']['refPath']}
        tool = 'EditorToolset.ObjectToolset.GetProperties'
        await epic(action,session,pid,tool)
        actual = (await epic(action,session,pid,tool,{'instance':ref,'properties':list(check['expect'])}))['returnValue']
        if isinstance(actual,str):
            actual = json.loads(actual)
        ok = matches(actual,check['expect'])
        record.setdefault('checks',[]).append(dict(phase=phase,object=ref,values=actual,ok=ok))
        need(ok, 'Reflected property mismatch. See checks.')


def visual(regions):
    # 64x18 scene samples, excluding HUD. Thresholds flag review only.
    def sample(rgb):
        y = [(54*r+183*g+19*b)//256 for r,g,b in zip(rgb[::3],rgb[1::3],rgb[2::3])]
        return dict(mean=round(sum(y)/len(y),2), dark=round(sum(v<=10 for v in y)/len(y),3),
                    clipped=round(sum(v>=248 for v in y)/len(y),3), span=max(y)-min(y))
    selected = [sample(regions[i]) for i in (0,len(regions)//2,-1)]
    warnings = []
    for name,predicate in [('dark',lambda r:r['dark']>.55), ('highlights',lambda r:r['clipped']>.25),
                           ('low_contrast',lambda r:r['span']<35)]:
        if any(predicate(row) for row in selected):
            warnings.append(name)
    return {'samples':selected,'review':warnings}


def compare(project, spec, record):
    if 'baseline' not in spec:
        return
    path = project.parent / 'Saved/PlayableRelay/Captures' / spec['baseline'] / 'receipt.json'
    old = json.loads(path.read_text('utf8'))
    need(old['map']==record['map'] and old['status']=='passed' and old['runId']==spec['baseline'],
         'Choose a successful baseline from the same map')
    first = old['video']['visual']['samples']
    last = record['video']['visual']['samples']
    record['comparison'] = {'baseline':old['runId'], 'meanLightDelta':[
        round(b['mean']-a['mean'],2) for a,b in zip(first,last)],
        'review':'Check camera, time and state alignment in both sets of keyframes.'}
