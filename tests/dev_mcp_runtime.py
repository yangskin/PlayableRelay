"""Exercise long-path project runtime staging, validation, and ownership guards."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

helper = Path(__file__).resolve().parents[1] / 'tools/dev_mcp_sources.py'


def run(*arguments, success=True):
    result = subprocess.run([sys.executable, '-I', str(helper), *map(str, arguments)], capture_output=True, text=True)
    if (result.returncode == 0) != success:
        raise AssertionError(result.stdout + result.stderr)
    return result


def extended(path):
    path = os.path.abspath(path)
    if os.name != 'nt' or path.startswith('\\\\?\\'):
        return path
    return '\\\\?\\UNC\\' + path[2:] if path.startswith('\\\\') else '\\\\?\\' + path


with tempfile.TemporaryDirectory(prefix='relay-runtime-', dir=extended(tempfile.gettempdir())) as temporary:
    root = Path(temporary)
    source = root / 'release'
    source.mkdir()
    content = b'verified runtime file\n'
    (source / 'file.txt').write_bytes(content)
    manifest = {'version':'fixture','files':{'file.txt':hashlib.sha256(content).hexdigest()}}
    (source / 'release-manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    parent = root
    for index in range(6):
        parent = parent / (('nested%02d-' % index) + 'x' * 32)
    os.makedirs(extended(parent))
    stage = parent / 'runtime-staging'
    run('runtime-copy', source, stage)
    assert len(str(stage / 'file.txt')) > 260
    run('runtime-verify', stage, source)
    with open(extended(stage / 'file.txt'), 'wb') as file:
        file.write(b'creator modification')
    failure = run('runtime-verify', stage, source, success=False)
    assert 'differs from its release manifest' in failure.stderr
    assert open(extended(stage / 'file.txt'), 'rb').read() == b'creator modification'
    existing = run('runtime-copy', source, stage, success=False)
    assert 'FileExistsError' in existing.stderr
    assert open(extended(stage / 'file.txt'), 'rb').read() == b'creator modification'
    bad = root / 'bad'
    bad.mkdir()
    (bad / 'release-manifest.json').write_text(json.dumps({'version':'fixture','files':{'../escape.txt':'0'*64}}),encoding='utf-8')
    escaped = root / 'escaped-stage'
    rejected = run('runtime-copy', bad, escaped, success=False)
    assert 'invalid archive path component' in rejected.stderr
    assert not (root / 'escape.txt').exists()
print('MCP_RUNTIME_LONG_GUARDS_OK')
