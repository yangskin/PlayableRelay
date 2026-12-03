"""Exercise the previous pinned editor plugin upgrade and preserve a creator's changes."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).resolve().parents[1] / 'tools/dev_mcp_sources.py'
LEGACY = '12f8327f3fb9efc54ab99758f80febd055ae4069:ue59-compat-1'


def run(*args, success=True):
    result = subprocess.run([sys.executable,'-I',str(SCRIPT),*map(str,args)],capture_output=True,text=True)
    if (result.returncode == 0) != success:
        raise RuntimeError(result.stdout + result.stderr)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-archive',required=True,type=Path)
    parser.add_argument('--new-source',required=True,type=Path)
    options = parser.parse_args()
    with TemporaryDirectory(prefix='UEEditor MCP managed upgrade ') as temp:
        base = Path(temp)
        original,project,stage = base/'original',base/'current',base/'stage'
        for folder in (original,project,stage):
            folder.mkdir()
        run('extract',options.previous_archive,original,'editor')
        run('plugin',original,project,LEGACY)
        run('plugin',options.new_source,stage,'candidate:ue59-support')
        source = next((project/'Source').rglob('*.cpp'))
        before = source.read_bytes()
        source.write_bytes(before+b'\n// creator extension\n')
        rejected = run('upgrade-legacy',options.previous_archive,project,stage,base,success=False)
        assert 'Preserve the project changes' in rejected.stderr and source.read_bytes().endswith(b'// creator extension\n')
        source.write_bytes(before)
        local = project/'Binaries'/'Win64'
        local.mkdir(parents=True)
        (local/'test-build-output').write_bytes(b'creator machine build')
        run('upgrade-legacy',options.previous_archive,project,stage,base)
        previous, = base.glob('previous-plugin-*')
        assert (previous/'Binaries/Win64/test-build-output').read_bytes() == b'creator machine build'
        assert (previous/'.playablerelay-revision').read_text() == LEGACY
        assert (project/'.playablerelay-revision').read_text() == 'candidate:ue59-support'
        print('EDITOR_PLUGIN_UPGRADE_OK')
