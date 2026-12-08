"""Exercise the pinned upstream Memory MCP against its real isolated Hub process.

This test is deliberately restricted to the disposable CI PostgreSQL service.
The Hub binds HTTPS to loopback; no worker, external LLM, real Hub, or user
credential is used. See .github/workflows/memory-hub-integration.yml.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from task_memory import connect


def require_disposable_database():
    url = os.environ.get('MEMORY_HUB_DATABASE_URL', '')
    parsed = urlsplit(url)
    if (os.environ.get('RELAY_ISOLATED_HUB_TEST') != '1' or
            parsed.scheme != 'postgresql+psycopg' or parsed.hostname != 'postgres' or
            parsed.username != 'relay_test' or parsed.password != 'disposable-fixture-only' or
            parsed.port not in (None, 5432) or parsed.path != '/relay_hub_test'):
        raise RuntimeError('Run only in the dedicated CI container with disposable postgres/relay_hub_test')


def accepted(response, action):
    if not response.get('ok') or response.get('status') != 'accepted' or response.get('authoritative') is not True:
        raise AssertionError(f'{action} was not accepted authoritatively: {response.get("error")}')
    return response


async def exercise(project: Path, task_id: str, device: str):
    async with connect(project) as invoke:
        command = {'action': 'create', 'command_id': 'create-' + uuid4().hex,
                   'task_id': task_id, 'title': 'Isolated task sync test'}
        created = accepted(await invoke('memory_task_sync', command), 'create')
        duplicate = accepted(await invoke('memory_task_sync', command), 'same create retry')
        assert duplicate.get('idempotent') is True
        task = created['task']
        assigned = accepted(await invoke('memory_task_sync', {
            'action': 'assign', 'command_id': 'assign-' + uuid4().hex, 'task_id': task_id,
            'expected_version': task['version'], 'expected_assignment_epoch': task['assignment_epoch'],
            'assignee': device,
        }), 'assign')
        task = assigned['task']
        claimed = accepted(await invoke('memory_task_sync', {
            'action': 'claim', 'command_id': 'claim-' + uuid4().hex, 'task_id': task_id,
            'expected_version': task['version'], 'expected_assignment_epoch': task['assignment_epoch'],
        }), 'claim')
        assert claimed['task']['state'] == 'active'
    # A new MCP process uses the same test identity and reads the actual Hub.
    async with connect(project) as invoke:
        detail = await invoke('memory_task_sync', {'action': 'task', 'task_id': task_id})
        assert detail.get('ok') and detail['task']['task_id'] == task_id and detail['task']['state'] == 'active'
        listing = await invoke('memory_task_sync', {'action': 'sync', 'state': 'all'})
        assert listing.get('ok') and any(row['task_id'] == task_id for row in listing['tasks'])
        history = await invoke('memory_task_sync', {'action': 'history', 'task_id': task_id})
        assert history.get('ok') and len(history.get('events', [])) >= 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream-root', type=Path, required=True)
    args = parser.parse_args()
    require_disposable_database()
    upstream = args.upstream_root.resolve(strict=True)
    hub = upstream / 'memory_hub'
    if not (hub / 'alembic.ini').is_file() or not (upstream / 'servers/memory_server/server.py').is_file():
        raise RuntimeError('Expected the complete, verified pinned upstream source archive')

    env = dict(os.environ, MEMORY_HUB_ENV='test', LLM_PROVIDER='fake', PYTHONUTF8='1',
               NO_PROXY='localhost,127.0.0.1', no_proxy='localhost,127.0.0.1')
    for name in ('OPENAI_API_KEY', 'DEEPSEEK_API_KEY', 'MEMORY_LLM_API_KEY', 'LLM_API_KEY',
                 'MEMORY_HUB_TOKEN', 'MEMORY_HUB_ENROLLMENT_TOKEN'):
        env.pop(name, None)
    subprocess.run([sys.executable, '-m', 'alembic', '-c', str(hub / 'alembic.ini'), 'upgrade', 'head'],
                   cwd=hub, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    from memory_hub.auth.tokens import create_token
    from memory_hub.db.models import AccessToken
    from memory_hub.db.session import create_session_factory
    project_id = 'relay-test-' + uuid4().hex
    token_id, token, secret_hash = create_token()
    with create_session_factory(env['MEMORY_HUB_DATABASE_URL'])() as session:
        session.add(AccessToken(token_id=token_id, token_secret_hash=secret_hash, token_prefix=token[:20],
                                user_id='isolated-test', project_id=project_id,
                                scopes=['events:write', 'context:read']))
        session.commit()

    with tempfile.TemporaryDirectory(prefix='relay-real-hub-') as directory:
        root = Path(directory)
        key, certificate = root / 'key.pem', root / 'cert.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', str(key), '-out', str(certificate), '-days', '1',
                        '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Trust only this temporary test certificate in child processes; do not
        # change machine trust or disable TLS verification.
        import certifi
        bundle = root / 'ca.pem'
        bundle.write_bytes(Path(certifi.where()).read_bytes() + b'\n' + certificate.read_bytes())
        bootstrap = root / 'bootstrap'
        bootstrap.mkdir()
        (bootstrap / 'sitecustomize.py').write_text(
            "import certifi, os\ncertifi.where = lambda: os.environ['RELAY_TEST_CA_BUNDLE']\n", encoding='utf-8')
        env.update(RELAY_TEST_CA_BUNDLE=str(bundle), PYTHONPATH=os.pathsep.join([str(bootstrap), str(upstream)]),
                   MEMORY_HUB_TOKEN=token, MEMORY_MCP_USER='isolated-test',
                   MEMORY_MCP_NO_AUTO_REPAIR='1', MEMORY_MCP_NO_FALLBACK_SERVER='1')
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        service = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'memory_hub.api.main:app',
                                    '--host', '127.0.0.1', '--port', str(port),
                                    '--ssl-keyfile', str(key), '--ssl-certfile', str(certificate),
                                    '--log-level', 'warning'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            import ssl
            from urllib.request import HTTPSHandler, ProxyHandler, build_opener
            address = f'https://127.0.0.1:{port}'
            tls = ssl.create_default_context(cafile=str(bundle))
            local_opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls))
            for _ in range(100):
                if service.poll() is not None:
                    raise RuntimeError('The upstream Hub process exited before becoming healthy')
                try:
                    with local_opener.open(address + '/healthz', timeout=1) as response:
                        if json.load(response).get('database') == 'ready':
                            break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError('The upstream Hub did not become healthy')
            project_dir = root / 'project'
            (project_dir / '.ai-memory').mkdir(parents=True)
            (project_dir / '.codex').mkdir()
            (project_dir / '.playablerelay/mcp/python-packages').mkdir(parents=True)
            project = project_dir / 'Fixture.uproject'
            project.write_text('{"FileVersion":3}', encoding='utf-8')
            config = {'shared_memory': {'enabled': True, 'server_url': address, 'project_id': project_id,
                                        'token_env': 'MEMORY_HUB_TOKEN', 'auto_enroll': False,
                                        'upload_enabled': False, 'read_enabled': True},
                      'llm_defaults': {'enabled': False},
                      'key_documents': {'renderers': {'prefer_order': ['deterministic']},
                                        'auto_rebuild': {'llm_gate': 'off'},
                                        'auto_team_settlement': {'llm_gate': 'off'}}}
            (project_dir / '.ai-memory/config.json').write_text(json.dumps(config), encoding='utf-8')
            # Match a deployed project. The client rejects launcher and source
            # paths inherited from a different checkout before starting stdio.
            runtime = project_dir / '.playablerelay/mcp'
            shutil.copyfile(ROOT / 'tools/dev_mcp_launcher.py', runtime / 'launcher.py')
            shutil.copyfile(ROOT / 'tools/task_memory_identity.py', runtime / 'task_memory_identity.py')
            shutil.copytree(upstream, runtime / 'memory', ignore=shutil.ignore_patterns('.git', '__pycache__'))
            args = [runtime / 'launcher.py', runtime / 'memory', runtime / 'python-packages',
                    'servers.memory_server', '--root', project_dir]
            toml = '[mcp_servers.project-memory-mcp]\ncommand = ' + json.dumps(sys.executable) + '\nargs = [' + ', '.join(json.dumps(str(item)) for item in args) + ']\n'
            (project_dir / '.codex/config.toml').write_text(toml, encoding='utf-8')
            # connect() takes the child environment from this process. The
            # ephemeral token never appears in command-line arguments or output.
            for name in ('RELAY_TEST_CA_BUNDLE', 'PYTHONPATH', 'MEMORY_HUB_TOKEN', 'MEMORY_MCP_USER',
                         'MEMORY_MCP_NO_AUTO_REPAIR', 'MEMORY_MCP_NO_FALLBACK_SERVER', 'NO_PROXY', 'no_proxy'):
                os.environ[name] = env[name]
            device = socket.gethostname().split('.', 1)[0]
            asyncio.run(exercise(project, 'task-' + uuid4().hex, device))
            print('REAL_UPSTREAM_HUB_TASK_SYNC_OK create, idempotent retry, assign, claim, read, sync, history')
        finally:
            service.terminate()
            try:
                service.wait(timeout=15)
            except subprocess.TimeoutExpired:
                service.kill()
                service.wait(timeout=5)


if __name__ == '__main__':
    main()
