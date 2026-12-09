"""Open a configured stdio MCP server using the selected project's managed SDK."""
from contextlib import asynccontextmanager
from datetime import timedelta
import json
import re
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


def package_directory(root):
    local = extended_path(root / '.playablerelay/mcp')
    active = local / 'generation.json'
    if active.is_file():
        key = json.loads(active.read_text('utf-8'))['generation']
        if not re.fullmatch(r'[0-9a-f]{64}', key):
            raise ValueError('Invalid managed MCP generation.')
        local = local / 'generations' / key
    return local / 'python-packages'


def project_servers(root):
    binding = extended_path(root / '.playablerelay/mcp/stdio.json')
    if binding.is_file():
        return json.loads(binding.read_text('utf-8-sig'))['mcpServers']
    with extended_path(root / '.codex/config.toml').open('rb') as stream:
        return tomllib.load(stream)['mcp_servers']


def bound_entry(project, server_name):
    root = project.parent
    entry = project_servers(root)[server_name]
    if entry.get('enabled', True) is not True:
        raise PermissionError(f'{server_name} is disabled. Ask the creator to review this project server.')
    args = entry.get('args', [])
    local = root / '.playablerelay/mcp'
    memory = server_name == 'project-memory-mcp'
    if (len(args) != (6 if memory else 4)
            or not os.path.samefile(args[0], extended_path(local / 'launcher.py'))
            or not os.path.samefile(args[2], extended_path(local / 'python-packages'))
            or args[3] != ('servers.memory_server' if memory else 'ue_editor_mcp.server_unified')
            or not os.path.samefile(Path(args[1]).parent if memory else Path(args[1]).parent.parent, extended_path(local))):
        raise ValueError(f'{server_name} is not bound to this project runtime. Review the managed configuration.')
    if memory:
        if args[4] != '--root' or not os.path.samefile(args[5], extended_path(root)):
            raise ValueError('Memory root belongs to another project. Reconfigure this checkout.')
    elif not os.path.samefile(entry['env']['UE_MCP_PROJECT'], extended_path(project)):
        raise ValueError('UEEditor descriptor belongs to another project. Reconfigure this checkout.')
    return entry


@asynccontextmanager
async def open_session(project, server_name, *, environment=None, timeout_seconds=120):
    project = Path(project).resolve(strict=True)
    if not project.is_file() or project.suffix.lower() != '.uproject':
        raise ValueError('Expected an existing .uproject descriptor.')
    deps = package_directory(project.parent)
    if not deps.is_dir():
        raise FileNotFoundError('Project MCP dependencies are missing. Configure the project MCP runtime.')
    entry = bound_entry(project, server_name)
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
