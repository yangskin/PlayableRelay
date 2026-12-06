"""Plan, submit once or resume a Tencent TokenHub 3D job. Python 3.11+, stdlib only."""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from tempfile import NamedTemporaryFile

MODELS = {'hy-3d-3.1': (3000, 1500000), 'hy-3d-3.0': (3000, 1500000),
          'tripo-3d-3.1': (1, 1500000), 'tripo-3d-p1': (50, 20000), 'tripo-3d-p2': (48, 50000)}
API = 'https://tokenhub.tencentmaas.com/v1/api/3d/'
LIMIT = 512 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def https(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None or parsed.port not in (443, None):
        raise ValueError('Expected an HTTPS image or output without credentials.')
    return parsed.hostname.lower()


def payload(opts):
    hy = opts.model.startswith('hy-')
    lo, hi = MODELS[opts.model]
    if not lo <= opts.faces <= hi:
        raise ValueError(f'Face range for {opts.model}: {lo}..{hi}')
    data = {'model': opts.model}
    if hy:
        data.update(face_count=opts.faces, enable_pbr=True)
    else:
        data.update(face_limit=opts.faces, texture=True, pbr=True)
    if opts.prompt is not None:
        if not opts.prompt.strip() or len(opts.prompt) > 1024:
            raise ValueError('Use a nonempty prompt up to 1024 characters.')
        data['prompt'] = opts.prompt
    elif opts.image:
        if not hy or opts.image.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp') or not 0 < opts.image.stat().st_size <= 6*1024*1024:
            raise ValueError('Local input requires Hy3D and a JPG, PNG or WebP up to 6 MiB.')
        data['image_base64'] = base64.b64encode(opts.image.read_bytes()).decode('ascii')
    elif opts.front:
        https(opts.front)
        views = {side: getattr(opts, side) for side in ('left', 'right', 'back') if getattr(opts, side)}
        for value in views.values():
            https(value)
        if hy:
            data['image_url'] = opts.front
            if views:
                data['multi_view_images'] = [dict(view_type=k, view_image_url=v) for k,v in views.items()]
        elif views:
            data['inputs'] = [{'front': opts.front}] + [{k:v} for k,v in views.items()]
        else:
            data['input'] = opts.front
    else:
        raise ValueError('Select one prompt, front URL or local image.')
    if not opts.front and (opts.left or opts.right or opts.back):
        raise ValueError('Additional views require --front.')
    return data


def post(method, data, key):
    req = urllib.request.Request(API + method, json.dumps(data).encode(),
        {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=60) as reply:
        return json.loads(reply.read(2 * 1024 * 1024))


def download(url, target):
    if not https(url).endswith(('.tencentcos.cn', '.myqcloud.com', '.tencentcos.com')):
        raise ValueError('Unexpected storage domain. Review provider output before downloading.')
    digest = hashlib.sha256()
    # Signed storage URL only. Never forward the API Authorization header.
    with urllib.request.build_opener(NoRedirect).open(url, timeout=90) as reply:
        with NamedTemporaryFile(dir=target.parent, delete=False) as f:
            tmp = Path(f.name)
            try:
                while block := reply.read(1024 * 1024):
                    if f.tell() + len(block) > LIMIT:
                        raise ValueError('Model exceeds 512 MiB.')
                    f.write(block)
                    digest.update(block)
                f.close()
                with tmp.open('rb') as src:
                    header = src.read(12)
                if len(header) < 12 or struct.unpack('<4sII', header) != (b'glTF', 2, tmp.stat().st_size):
                    raise ValueError('Expected a complete GLB v2 file.')
                os.link(tmp, target)
            finally:
                f.close()
                tmp.unlink(missing_ok=True)
    return digest.hexdigest()


def checkpoint(folder, state):
    with NamedTemporaryFile('w', dir=folder, delete=False, encoding='utf-8') as file:
        json.dump(state, file, indent=2)
    os.replace(file.name, folder/'job.json')


def run(opts):
    folder = opts.output.resolve()
    if opts.resume:
        if any((opts.prompt, opts.front, opts.image, opts.left, opts.back, opts.right, opts.submit)):
            raise ValueError('Resume accepts an existing job directory only.')
        prior = json.loads((folder/'job.json').read_text('utf-8'))
        state = {k: prior[k] for k in ('model', 'id')}
        if state['model'] not in MODELS or not re.fullmatch(r'[\w-]{1,128}', state['id'], re.ASCII):
            raise ValueError('Invalid job record.')
        if (folder/'model.glb').exists():
            raise ValueError('Output already exists. Verify the saved digest.')
    else:
        data = payload(opts)
        state = dict(model=opts.model, faces=opts.faces, pbr=True, input=list(data)[-1],
                     request_sha256=hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest())
        if not opts.submit:
            return dict(state, status='planned', paidSubmission=False)
    key = (getpass.getpass('TokenHub API key: ') if opts.ask_key else os.getenv('TOKENHUB_API_KEY', '')).strip()
    if not key or not key.isascii() or not key.isprintable():
        raise ValueError('Set TOKENHUB_API_KEY locally or use --ask-key.')
    if not opts.resume:
        folder.mkdir(parents=True, exist_ok=False)
        checkpoint(folder, dict(state, status='submission_unconfirmed'))
        try:
            job = post('submit', data, key)
        except urllib.error.HTTPError as exc:
            # Record only numeric provider codes. Error text may echo request content.
            state.update(status='submission_unconfirmed', http_status=exc.code)
            try:
                failure = json.loads(exc.read(65536))
                code = str(failure.get('error', {}).get('code', ''))
                if re.fullmatch(r'[0-9]{3,10}', code):
                    state['provider_code'] = code
            except (ValueError, AttributeError, OSError):
                pass
            checkpoint(folder, state)
            raise
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', str(job.get('id') or '')):
            raise ValueError('No confirmed job ID. Check billing and provider history before resubmitting.')
        state.update(id=str(job['id']), status='submitted')
        checkpoint(folder, state)
    deadline = time.monotonic() + opts.timeout
    while True:
        job = post('query', {k:state[k] for k in ('id','model')}, key)
        if str(job.get('id', state['id'])) != state['id']:
            raise ValueError('Unexpected response job ID.')
        status = job.get('status')
        if status not in ('failed','completed','in_progress','queued'):
            raise ValueError('Unknown job state. Resume the same job.')
        state['status'] = status
        if type(job.get('credits_consumed')) in (int, float):
            state['credits'] = job['credits_consumed']
        checkpoint(folder, state)
        if status == 'failed':
            raise ValueError('Generation failed. Check provider history.')
        if status == 'completed':
            url = (job.get('output', {}).get('model_url') if state['model'].startswith('tripo-')
                   else next((f['url'] for f in job['data'] if f['type'].lower() == 'glb'), None))
            if not url:
                raise ValueError('No GLB in completed job.')
            state.update(sha256=download(url, folder/'model.glb'), status='downloaded')
            checkpoint(folder, state)
            return state
        if time.monotonic() >= deadline:
            raise ValueError('Polling timed out. Resume the same job.')
        time.sleep(6)


def parse(args=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--model', choices=MODELS, default='hy-3d-3.1')
    p.add_argument('--faces', type=int, default=5000)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--prompt')
    src.add_argument('--image', type=Path)
    src.add_argument('--front')
    src.add_argument('--resume', action='store_true')
    for side in ('left','right','back'):
        p.add_argument('--'+side)
    p.add_argument('--submit', action='store_true', help='Send one billable generation request.')
    p.add_argument('--ask-key', action='store_true')
    p.add_argument('--timeout', type=int, default=900)
    return p.parse_args(args)


if __name__ == '__main__':
    try:
        print(json.dumps(run(parse())))
    except urllib.error.HTTPError as exc:
        sys.exit(f'TokenHub or download HTTP {exc.code}. Check job.json before retrying.')
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        # urllib exceptions and malformed service replies may include signed URLs.
        sys.exit(str(exc) if type(exc) is ValueError and '://' not in str(exc)
                 else f'{type(exc).__name__}. Check job.json before retrying.')
