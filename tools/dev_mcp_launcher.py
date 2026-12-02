"""Launch an MCP server with the embedded Python's isolated path configuration."""
import os
import runpy
import sys

source, packages, module, *arguments = sys.argv[1:]
sys.path[:0] = [source, packages]
sys.path[:0] = [os.path.join(packages, 'win32'), os.path.join(packages, 'win32', 'lib')]
if hasattr(os, 'add_dll_directory'):
    _dll_directory = os.add_dll_directory(os.path.join(packages, 'pywin32_system32'))
if os.name == 'nt' and module == 'servers.memory_server' and any(a.startswith('\\\\?\\') for a in arguments):
    # Upstream strips the extended prefix after resolving paths. Keep it for
    # both candidates and allowed roots, preserving the existing containment
    # checks while allowing the journal to exceed Windows MAX_PATH.
    from servers.memory_server import memory_paths
    from pathlib import Path
    def _normalize_long_path(path):
        value = str(path.resolve())
        if not value.startswith('\\\\?\\'):
            value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value)
        return Path(value)
    memory_paths._normalize_path = _normalize_long_path
sys.argv = [module, *arguments]
runpy.run_module(module, run_name="__main__")
