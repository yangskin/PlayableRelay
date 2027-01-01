"""Project-local MCP readiness and verified task transactions for shell-capable clients."""
import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import task_memory
import ue_mcp_client as ue
from project_mcp_session import extended_path


def required(data, name):
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'Missing {name}')
    return value.strip()


async def memory(call, op, **args):
    tool = 'memory_write' if op in ('record', 'checkpoint') else 'memory_read'
    data = await call(tool, {'operation': op, **args})
    if data.get('error') == 'not_found' and op in ('search_records', 'latest_memories'):
        return {'results': [], 'latest_memories': []}
    if not data.get('ok'):
        error = data.get('error', 'no success receipt')
        if error == 'replica_identity_failed':
            raise RuntimeError('Memory replica identity unavailable. Verify this checkout and its initial '
                               'setup permission. Preserve existing IDs and retry the same handle after repair.')
        raise RuntimeError(f"Memory {op} failed: {error}")
    return data


def compact_record(content):
    body = re.sub(r'^RelayDecision[0-9a-f]{32}\s*', '', content)
    preview = body[:240]
    if len(body) > 240 and body != content:
        evidence, sep, remaining = body.rpartition('\n\nremaining: ')
        if sep and '\n\nverified: ' in evidence:
            verified = evidence.rsplit('\n\nverified: ', 1)[1]
            preview = f'remaining: {remaining[:112]}\nverified: {verified[:104]}'
    return dict(preview=preview, truncated=len(body) > 240)


def recall_only(action, args):
    mode = args.get('mode')
    if 'mode' in args:
        if mode not in ('develop', 'recall'):
            raise ValueError('Choose mode develop or recall.')
        if mode == 'recall' and (action != 'task-resume' or args.get('creator_reason') is not None):
            raise ValueError('Use task-resume without a creator reason for recall.')
        return mode == 'recall'
    if action == 'task-begin' and 'creator_reason' not in args:
        raise ValueError("Set creator_reason to the creator's project-safe reason quoted from user_goal, "
                         "or JSON null when the creator supplied no reason. Retry task-begin before editing.")
    return 'creator_reason' not in args


async def editor(project, live, inspect=None):
    descriptor = json.loads(extended_path(project).read_text('utf-8-sig'))
    if any(p.get('Name') == 'UEEditorMCP' and not p.get('Enabled', True)
           for p in descriptor.get('Plugins', [])):
        raise PermissionError('UEEditorMCP plugin explicitly disabled. Ask the creator before enabling it.')
    async with ue.connect(project) as session:
        tools = {tool.name for tool in (await session.list_tools()).tools}
        if not {'ue_actions_schema', 'ue_actions_search', 'ue_actions_run'} <= tools:
            raise RuntimeError('UEEditor MCP action tools missing')
        action = 'editor.get_project_identity'
        schema = await ue.call(session, 'ue_actions_schema', {'action_id': action})
        if not schema.get('success') or schema.get('id') != action:
            raise RuntimeError('Missing editor identity schema')
        if not live:
            return {'ok': True, 'schema': action, 'live_editor': 'unchecked'}
        result = await ue.call(session, 'ue_actions_run', {'action_id': action, 'params': {}})
        identity = result.get('data', result)
        if not result.get('success') or not identity.get('pid'):
            raise RuntimeError('Editor listener unavailable. Check the plugin and use the discovered project.open_editor action if needed.')
        if not os.path.samefile(required(identity, 'project_file'), extended_path(project)):
            raise ValueError('Connected editor belongs to a different project')
        native_id = 'project.native_status'
        schema = await ue.call(session, 'ue_actions_schema', {'action_id': native_id})
        if not schema.get('success'):
            raise RuntimeError('Missing project.native_status. Check the managed runtime version.')
        native = await ue.call(session, 'ue_actions_run', {'action_id': native_id, 'params': {}})
        if not native.get('success') or native.get('pid') != identity['pid']:
            raise RuntimeError('Epic MCP is not verified for this editor: ' + str(native))
        result = {'ok': True, 'live_editor': 'verified', 'pid': identity['pid'], 'nativeMcp': native}
        if inspect is not None:
            from ue_inspect import inspect_live
            result['inspection'] = await inspect_live(session, ue.call, identity['pid'], inspect)
        return result


def failure(exc):
    while getattr(exc, 'exceptions', None):
        exc = exc.exceptions[0]
    denied = isinstance(exc, PermissionError)
    return {'ok': False, 'error': type(exc).__name__, 'message': str(exc) or 'MCP connection timed out',
            'next': ('Ask the creator to review the denied permission or disabled service. Respect refusal.'
                     if denied else 'Check the selected project, local runtime and server configuration. Retry the failed operation.')}


async def probe_editor(project, live, inspect=None):
    try:
        return await asyncio.wait_for(editor(project, live, inspect), timeout=115 if live else 35)
    except Exception as exc:
        return failure(exc)


def state_file(project, handle):
    if not re.fullmatch('[0-9a-f]{32}', handle):
        raise ValueError('Invalid task handle')
    return extended_path(project.parent / '.playablerelay/mcp' / ('session-' + handle + '.json'))


def private_prompts(args):
    """Only explicit creator messages belong here. Never infer them from an agent goal."""
    prompts = args.get('user_prompts', [])
    if not isinstance(prompts, list) or len(prompts) > 64:
        raise ValueError('user_prompts must be an array of up to 64 project-safe messages')
    result = []
    for prompt in prompts:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 32768:
            raise ValueError('Expected a non-empty project-safe message up to 32768 characters')
        # Defense in depth. The caller must omit sensitive content before sending it.
        prompt = re.sub(r'(?i)\b(?:bearer\s+|(?:api[_-]?key|password|secret|access_token|token)\s*[:=]\s*)\S+'
                        r'|(?:sk-|gh[pousr]_)[\w-]{12,}|-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*',
                        '[redacted]', prompt)
        result.append(prompt)
    return result


def remember_event(project, handle, task_id, prompts, event, **progress):
    # Local only, outside project_shared. Stable event names deduplicate a lost reply.
    root = state_file(project, handle).parent / 'request-log'
    root.mkdir(exist_ok=True)
    if root.resolve() != root.parent.resolve() / root.name:
        raise ValueError('Unbound private request log')
    key = sha256((handle + ':' + event).encode()).hexdigest()
    dest = root / (key + '.json')
    if dest.exists():
        return
    data = dict(at=datetime.now(timezone.utc).isoformat(), task_id=task_id,
                session=sha256(handle.encode()).hexdigest()[:16], prompts=prompts, **progress)
    tmp = root / (uuid4().hex + '.tmp')
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


async def start(project, args, action, navigation):
    async with task_memory.connect(project, require_record_read=True) as call:
        if action == 'mcp-status':
            await memory(call, 'latest_memories', include_scopes=['project_shared'], top_k=1)
            return {'ok': True, 'operation': 'latest_memories'}
        handle = uuid4().hex
        goal = required(args, 'user_goal').replace('\r\n', '\n').replace('\r', '\n')
        read_only = recall_only(action, args)
        prompts = private_prompts(args) if not read_only else []
        creator_reason = None
        if args.get('creator_reason') is not None:
            creator_reason = required(args, 'creator_reason').replace('\r\n', '\n').replace('\r', '\n')
            if creator_reason not in goal:
                raise ValueError("creator_reason must quote the creator's words from user_goal")
        ctx = await memory(call, 'task_context', user_goal=goal,
                           client_session_id=handle, agent_id=args.get('agent_id', 'playablerelay'),
                           brief_use_llm=False)
        keys = {key: required(ctx, key) for key in ('context_token', 'task_id')}
        token = {'context_token': keys['context_token']}
        # A new task_id would hide earlier decisions. Never pass it to cross-task reads.
        concise = args.get('view') == 'compact' and not read_only and not args.get('query')
        recent = await memory(call, 'latest_memories', include_scopes=['project_shared'],
                              top_k=3 if concise else 10, **token)
        rows = recent['latest_memories']
        if args.get('query'):
            hits = await memory(call, 'search_records', query=required(args, 'query'),
                                include_scopes=['project_shared'], **token)
            rows = hits['results'] + rows
        history = {}
        records = {}
        if args.get('view', 'full') not in ('compact', 'full'):
            raise ValueError('Choose compact or full history')
        compact = args.get('view') == 'compact'
        seen = set()
        for row in rows:
            rid = required(row, 'id')
            if rid in seen:
                continue
            seen.add(rid)
            content = await task_memory.record_body(call, required(row, 'path'), rid, **token)
            if not task_memory.is_readiness_record(project, rid, content):
                if compact:
                    records[rid] = [row['path'], sha256(content.encode()).hexdigest()]
                    history[rid] = compact_record(content)
                else:
                    history[rid] = content
            if len(history) >= (1 if concise else 5):
                break
        binding = []
        if not read_only:
            from project_brief import task_state
            state = task_state(project, binding)
            if state:
                navigation.update(state)
            if prompts:
                remember_event(project, handle, keys['task_id'], prompts, 'request',
                               status=action, plan=navigation.get('plan'))
        with state_file(project, handle).open('x', encoding='utf-8') as out:
            json.dump(dict(keys, project=str(project), creator_reason=creator_reason,
                            read_only=read_only, records=records, binding=binding, compact=compact), out)
        return {'ok': True, 'handle': handle, 'task_id': keys['task_id'], 'history': history,
                'brief': None if compact else ctx.get('task_brief'),
                'creator_reason': creator_reason, 'read_only': read_only}


@contextmanager
def transaction_lock(project, args):
    # The OS releases the byte-range lock even on a killed client. Retries can
    # recover a lost write response by searching for the same durable marker.
    import msvcrt
    path = state_file(project, required(args, 'handle'))
    with path.open('r+b') as stream:
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError('Task operation already active. Retry this handle after it returns.') from exc
        try:
            yield json.loads(stream.read().decode('utf-8'))
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


async def complete(project, args, action, state):
    handle = required(args, 'handle')
    if os.path.normcase(state.pop('project')) != os.path.normcase(str(project)):
        raise ValueError('Task belongs to a different checkout')
    state.pop('records', None)
    creator_reason = state.pop('creator_reason', None)
    if state.pop('read_only', False):
        raise ValueError('This handle is for read-only recall. For development use mode=develop with task-resume.')
    binding = state.pop('binding', None)
    compact = state.pop('compact', False)
    checkpoint = action == 'task-checkpoint'
    milestone = action == 'task-record'
    prompts = private_prompts(args)
    outcome = args.get('outcomeId')
    if outcome is not None and (not milestone or not isinstance(outcome, str)
                                or not re.fullmatch('[0-9a-f]{16}', outcome)):
        raise ValueError('Pass the current plan outcomeId to task-record only when proven')
    if outcome and not binding:
        raise ValueError('No project board bound. Use task-resume in develop mode and check the current plan.')
    from project_brief import refresh_plan
    async with task_memory.connect(project, require_record_read=True) as call:
        if checkpoint:
            phase = required(args, 'task_phase')
            result = await memory(call, 'checkpoint', task_phase=phase, **state)
            if compact:
                result = dict(ok=True, operation='checkpoint', task_id=state['task_id'], task_phase=phase)
            progress = refresh_plan(project, binding)
            if prompts:
                remember_event(project, handle, state['task_id'], prompts, 'checkpoint:' + phase + json.dumps(prompts),
                               status='interrupted', phase=phase, **progress)
            return dict(result, recorded='checkpoint', **progress)
        fields = dict(args)
        if isinstance(fields.get('paths'), list) and all(isinstance(p, str) for p in fields['paths']):
            fields['paths'] = ', '.join(fields['paths'])
        if milestone:
            fields['verified'] = required(args, 'evidence')
        body = '\n\n'.join(f'{k}: {required(fields, k)}' for k in ('paths', 'reason', 'verified', 'remaining'))
        if outcome:
            body = 'outcome: ' + outcome + '\n\n' + body
        if creator_reason is not None:
            body = f"creator_reason: {creator_reason}\n\n{body}"
        marker = 'RelayDecision' + (sha256((handle + '\n' + body).encode()).hexdigest()[:32] if milestone else handle)
        text = marker + '\n\n' + body
        # Also handles a lost write response, even if the original client exited.
        existing = await memory(call, 'search_records', query=marker, **state)
        matches = [r for r in existing['results'] if marker in (r.get('snippet', '') + r.get('title', ''))]
        if len(matches) > 1:
            raise RuntimeError('Duplicate task records. Review before continuing.')
        record = matches[0] if matches else await memory(call, 'record', record_kind='decision',
            scope='project_shared', distill=False, content_markdown=text, **state)
        rid, saved = required(record, 'id'), required(record, 'path')
    async with task_memory.connect(project) as independent:
        content = await task_memory.record_body(independent, saved, rid, **state)
        if text.replace('\r\n', '\n').replace('\r', '\n') != content:
            raise RuntimeError('Decision readback mismatch. Inspect the existing record before retrying.')
    progress = refresh_plan(project, binding, (outcome, rid) if outcome else None)
    if outcome and not progress.get('plan', {}).get('progress'):
        progress.setdefault('plan', {})['progress'] = 'check-plan'
    if milestone or prompts:
        remember_event(project, handle, state['task_id'], prompts, marker, status='recorded',
                       decision=rid, remaining=fields['remaining'], **progress)
    if milestone:
        return dict(ok=True, recordVerified=True, id=rid, reused=bool(matches),
                    creator_reason_verified=creator_reason is not None, **progress)
    return {'ok': True, 'verified': True, 'recorded': 'decision', **progress,
            'id': rid, 'path': saved, 'task_id': state['task_id'],
            'reused': bool(matches), 'creator_reason_verified': creator_reason is not None,
            'decision_sha256': sha256(text.encode()).hexdigest()}


async def run(action, project, args):
    if not isinstance(args, dict) or project.suffix.lower() != '.uproject' or not project.is_file():
        raise ValueError('Expected one .uproject and a JSON object')
    if action == 'compare-evidence':
        from ue_inspect import compare_evidence
        return compare_evidence(project, args)
    if action == 'task-read':
        rid = required(args, 'id')
        with transaction_lock(project, args) as state:
            if os.path.normcase(state['project']) != os.path.normcase(str(project)) or rid not in state.get('records', {}):
                raise ValueError('Select a record from this compact task in this checkout')
            path, digest = state['records'][rid]
            async with task_memory.connect(project, require_record_read=True) as call:
                body = await asyncio.wait_for(task_memory.record_body(
                    call, path, rid, context_token=state['context_token']), 60)
            if sha256(body.encode()).hexdigest() != digest:
                raise RuntimeError('Record changed. Refresh with task-resume.')
            return {'ok': True, 'id': rid, 'content': body}
    if action in ('task-record', 'task-finish', 'task-checkpoint'):
        with transaction_lock(project, args) as state:
            return await asyncio.wait_for(complete(project, args, action, state), 120)
    status = action == 'mcp-status'
    live = args.get('check_editor') is True
    # Probe separately: losing the editor must not prevent Memory recovery.
    if 'inspect' in args and not (status and live and isinstance(args['inspect'], dict)):
        raise ValueError('Use inspect with mcp-status and check_editor=true')
    editor_state = await probe_editor(project, live, args.get('inspect'))
    navigation = {}
    try:
        mem = await asyncio.wait_for(start(project, args, action, navigation), 120)
    except Exception as exc:
        mem = failure(exc)
    if navigation and mem['ok']:
        navigation['editor'] = editor_state.get('live_editor', 'unverified')
    return {'ok': mem['ok'] and (editor_state['ok'] or not (status or live)),
            'project': project.name, 'transport': 'project-stdio', 'native_client': 'unverified',
            'memory': mem, 'ueEditor': editor_state, **({'workspace': navigation} if navigation and mem['ok'] else {})}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['mcp-status', 'task-begin', 'task-resume', 'task-read',
                                           'task-checkpoint', 'task-record', 'task-finish', 'compare-evidence'])
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--args-file', type=Path)
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        request = json.loads(extended_path(options.args_file).read_text('utf-8-sig')) if options.args_file else {}
        receipt = asyncio.run(run(options.action, options.project.resolve(strict=True), request))
    except Exception as exc:
        receipt = failure(exc)
    print(json.dumps(receipt, ensure_ascii=False))
    sys.exit(0 if receipt['ok'] else 1)
