"""Call the configured project Memory MCP with native JSON arguments.

Usage: python task_memory.py --project <uproject> --tool <tool> --args-file <json>
The installed project MCP runtime's python-packages must exist. No task state is
emulated locally; the upstream task hub is the only task authority.
"""
from hashlib import sha256
import argparse
from contextlib import asynccontextmanager
import asyncio
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import bound_entry, extended_path

ALLOWED_TOOLS = {'memory_task_sync', 'memory_read', 'memory_write'}

PROJECT_READINESS_BODY = ('PlayableRelayProjectMemoryReadinessV2\n\nThe project uses local Memory MCP for shared '
                          'decisions. Verify a decision by reading it from a fresh connection.')
TASK_READINESS_BODY = ('PlayableRelayTaskMemoryReadinessV2\n\nTask-scoped memory is available. '
                       'Read the current project rules before continuing development.')


def is_readiness_record(project, rid, body):
    if body not in (PROJECT_READINESS_BODY, TASK_READINESS_BODY):
        return False
    if not rid.isascii() or not rid.replace('_', '').isalnum():
        return False
    proof = project.parent / '.playablerelay/mcp/readiness' / rid
    if extended_path(proof).is_file():
        return True
    # Existing installations saved both verified IDs in their environment receipt.
    try:
        receipt = json.loads(extended_path(project.parent / 'Saved/PlayableRelay/environment-ready.json').read_text('utf-8-sig'))
    except FileNotFoundError:
        return False
    return rid in (receipt.get('memoryRecordId'), (receipt.get('taskMemory') or {}).get('recordId'))

async def record_body(call, path, rid, **context):
    """Read one complete, ID-verified body through the bound Memory MCP."""
    cursor = (1, 0)
    parts = []
    digest = None
    while True:
        page = await call('memory_read', dict(operation='get', path=path, record_id=rid,
                                              start_line=cursor[0], start_column=cursor[1], **context))
        if not page.get('ok'):
            raise RuntimeError('Memory record read failed: ' + str(page.get('error')))
        if (page.get('record_id') != rid or page.get('truncated') is not False
                or page.get('response_truncated') or (page.get('start_line'), page.get('start_column')) != cursor
                or not isinstance(page.get('content'), str)):
            raise RuntimeError('Incomplete or mismatched Memory record page')
        page_digest = page.get('body_sha256')
        if not isinstance(page_digest, str) or len(page_digest) != 64:
            raise RuntimeError('Missing Memory record digest')
        if digest is not None and page_digest != digest:
            raise RuntimeError('Memory record changed during readback. Retry the read.')
        digest = page_digest
        parts.append(page['content'])
        if page['next_line'] is None:
            break
        following = (page['next_line'], page['next_column'])
        if any(type(n) is not int for n in following) or following[1] < 0 or following <= cursor or not parts[-1]:
            raise RuntimeError('Invalid Memory record page cursor')
        cursor = following
    body = ''.join(parts)
    if sha256(body.encode('utf-8')).hexdigest() != digest:
        raise RuntimeError('Memory record digest did not match its content')
    return body


@asynccontextmanager
async def connect(project, *, require_record_read=False):
    """Open one native Memory MCP session; yield an async invoke(tool, arguments)."""
    project = Path(project).resolve(strict=True)
    if project.suffix.lower() != '.uproject':
        raise ValueError('project must be an existing .uproject')
    project_root = project.parent
    packages = extended_path(project_root / '.playablerelay' / 'mcp' / 'python-packages')
    if not packages.is_dir():
        raise ValueError('Memory MCP dependencies are missing; configure this project first')
    for entry in reversed([str(packages), str(packages / 'win32'), str(packages / 'win32' / 'lib')]):
        if entry not in sys.path:
            sys.path.insert(0, entry)
    dll_handle = None
    if hasattr(os, 'add_dll_directory') and (packages / 'pywin32_system32').is_dir():
        dll_handle = os.add_dll_directory(str(packages / 'pywin32_system32'))
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        entry = bound_entry(project, 'project-memory-mcp')
        env = dict(os.environ)
        env.update(entry.get('env', {}))
        env.update(PYTHONUTF8='1', MEMORY_MCP_NO_AUTO_REPAIR='1', MEMORY_MCP_NO_FALLBACK_SERVER='1')
        server = StdioServerParameters(command=entry['command'], args=entry.get('args', []), env=env)
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                if require_record_read:
                    schemas = (await session.list_tools()).tools
                    reader = next((tool for tool in schemas if tool.name == 'memory_read'), None)
                    if reader is None or 'record_id' not in reader.inputSchema.get('properties', {}):
                        raise RuntimeError('This project needs Memory MCP 0.5.13 or newer for verified reads. '
                                           'Update its bound Memory server and reopen the project session.')

                async def invoke(tool, arguments):
                    if tool not in ALLOWED_TOOLS or not isinstance(arguments, dict):
                        raise ValueError('Expected a supported Memory tool and a JSON object')
                    response = await session.call_tool(tool, arguments)
                    text = '\n'.join(item.text for item in response.content if item.type == 'text')
                    if response.isError:
                        raise RuntimeError('Memory MCP tool failed: ' + text)
                    data = json.loads(text)
                    if not isinstance(data, dict):
                        raise ValueError('Memory MCP returned non-object JSON')
                    return data
                yield invoke
    finally:
        if dll_handle is not None:
            dll_handle.close()


async def call(project, tool, arguments):
    """Invoke one native Memory MCP tool and return its parsed JSON response."""
    async with connect(project) as invoke:
        return await invoke(tool, arguments)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    parser.add_argument('--tool', required=True, choices=sorted(ALLOWED_TOOLS))
    parser.add_argument('--args-file', required=True, type=Path)
    args = parser.parse_args()
    try:
        with extended_path(args.args_file).open(encoding='utf-8-sig') as file:
            arguments = json.load(file)
        data = asyncio.run(call(args.project, args.tool, arguments))
        print(json.dumps(data, ensure_ascii=False))
        return 0 if data.get('ok') else 1
    except Exception as error:
        # anyio/asyncio may wrap a server exit in nested ExceptionGroups.
        leaves = [error]
        while any(isinstance(item, BaseExceptionGroup) for item in leaves):
            leaves = [leaf for item in leaves for leaf in (item.exceptions if isinstance(item, BaseExceptionGroup) else (item,))]
        leaf = leaves[0] if leaves else error
        message = str(leaf) or 'Memory MCP session ended unexpectedly'
        invalid_input = isinstance(leaf, (ValueError, KeyError, FileNotFoundError)) or 'input validation error' in message.lower()
        retryable = not invalid_input
        print(json.dumps({'ok': False, 'error': 'task_memory_client_error', 'message': message,
                          'retryable': retryable,
                          'recovery': ('Correct the request or input paths before retrying.' if invalid_input else
                                       'Check the project MCP configuration and local runtime before retrying.')}, ensure_ascii=False))
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
