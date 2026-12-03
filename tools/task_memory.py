"""Call the configured project Memory MCP with native JSON arguments.

Usage: python task_memory.py --project <uproject> --tool <tool> --args-file <json>
The installed project MCP runtime's python-packages must exist. No task state is
emulated locally; the upstream task hub is the only task authority.
"""
import argparse
from contextlib import asynccontextmanager
import asyncio
import json
import os
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import extended_path

ALLOWED_TOOLS = {'memory_task_sync', 'memory_read', 'memory_write'}

@asynccontextmanager
async def connect(project):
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
        with extended_path(project_root / '.codex' / 'config.toml').open('rb') as file:
            entry = tomllib.load(file)['mcp_servers']['project-memory-mcp']
        env = dict(os.environ)
        env.update(entry.get('env', {}))
        env.update(PYTHONUTF8='1', MEMORY_MCP_NO_AUTO_REPAIR='1', MEMORY_MCP_NO_FALLBACK_SERVER='1')
        server = StdioServerParameters(command=entry['command'], args=entry.get('args', []), env=env)
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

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
