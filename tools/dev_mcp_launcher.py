"""Launch an MCP server with the embedded Python's isolated path configuration."""
import os
import runpy
import sys

source, packages, module, *arguments = sys.argv[1:]
sys.path[:0] = [source, packages]
sys.path[:0] = [os.path.join(packages, 'win32'), os.path.join(packages, 'win32', 'lib')]
if hasattr(os, 'add_dll_directory'):
    _dll_directory = os.add_dll_directory(os.path.join(packages, 'pywin32_system32'))
sys.argv = [module, *arguments]
runpy.run_module(module, run_name="__main__")
