"""Resolve a stable per-Windows-user anonymous identity without project writes."""
import os
from pathlib import Path
import re
import uuid


def identity():
    configured = os.environ.get('MEMORY_MCP_USER', '').strip()
    if configured:
        return configured
    local = os.environ.get('LOCALAPPDATA')
    if not local:
        raise RuntimeError('LOCALAPPDATA is required for the local Memory identity')
    directory = Path(local) / 'PlayableRelay'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / 'memory-user-id.txt'
    value = 'creator-' + uuid.uuid4().hex
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(descriptor, 'w', encoding='ascii') as file:
            file.write(value + '\n')
    # Concurrent startup can observe a newly created file before it is written.
    for _ in range(20):
        value = path.read_text(encoding='ascii').strip()
        if re.fullmatch(r'creator-[0-9a-f]{32}', value):
            return value
        import time
        time.sleep(0.05)
    raise RuntimeError('Memory identity file is invalid or incomplete; preserve it and repair it before retrying')
