"""Open a configured stdio MCP server using the selected project's managed SDK."""
from contextlib import asynccontextmanager
from datetime import timedelta
import os
from pathlib import Path
import sys
import tomllib


def extended_path(path):
    """Use Win32 extended-length paths for project-scoped filesystem I/O."""
    value = os.path.abspath(os.fspath(path))
    if os.name == 'nt' and not value.startswith('\\\\?\\'):
        value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value)
    return Path(value)


@asynccontextmanager
async def open_session(project, server_name, *, environment=None, timeout_seconds=120):
    project = Path(project).resolve(strict=True)
    if not project.is_file() or project.suffix.lower() != '.uproject':
        raise ValueError('Expected an existing .uproject descriptor.')
    deps = extended_path(project.parent / '.playablerelay/mcp/python-packages')
    if not deps.is_dir():
        raise FileNotFoundError('Project MCP dependencies are missing. Configure the project MCP runtime.')
    with extended_path(project.parent / '.codex/config.toml').open('rb') as stream:
        entry = tomllib.load(stream)['mcp_servers'][server_name]
    for folder in (deps / 'win32/lib', deps / 'win32', deps):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    dll = None
    if hasattr(os, 'add_dll_directory') and (deps / 'pywin32_system32').is_dir():
        dll = os.add_dll_directory(str(deps / 'pywin32_system32'))
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        env = {**os.environ, **entry.get('env', {}), 'PYTHONUTF8': '1', **(environment or {})}
        server = StdioServerParameters(command=entry['command'], args=entry.get('args', []), env=env, cwd=project.parent)
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=timeout_seconds)) as session:
                await session.initialize()
                yield session
    finally:
        if dll is not None:
            dll.close()
