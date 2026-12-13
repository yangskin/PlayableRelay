"""Check the release's offline tool interpreter and locked dependencies."""

import json
from pathlib import Path
import sys
import sysconfig


def check(lock_path):
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    actual = f"{sys.version_info.major}.{sys.version_info.minor}"
    supported = [lock["python_minor"], *lock.get("compatible_python_minors", [])]
    if sys.implementation.name != "cpython" or actual not in supported:
        raise RuntimeError(f"{lock_path.name} requires CPython {' or '.join(supported)}, found {sys.version}")
    if sysconfig.get_platform() != lock["platform"]:
        raise RuntimeError(f"{lock_path.name} requires {lock['platform']}, found {sysconfig.get_platform()}")
    if lock["packages"]:
        raise RuntimeError(f"Unexpected third-party dependencies in {lock_path.name}")
    return sys.version.split()[0]


if __name__ == "__main__":
    version = check(Path(__file__).with_name("tool-python.lock.json"))
    print(f"PLAYABLERELAY_OFFLINE_TOOL_OK python={version} third_party_packages=0")
