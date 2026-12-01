"""Execute one released Python probe with Python socket and process creation denied.

Set RELAY_TEST_PROBE to its absolute path, then execute this driver with the
tool interpreter or in a disposable editor commandlet using -ExecutePythonScript.
The editor's own native services are outside this Python-level check.
"""

import os
from pathlib import Path
import runpy
import socket
import sys


def run():
    probe = Path(os.environ["RELAY_TEST_PROBE"]).resolve(strict=True)
    active = True

    def deny_external(event, args):
        if active and (event.startswith("socket.") or event in {
            "subprocess.Popen", "os.system", "os.spawn", "os.posix_spawn", "os.exec",
            "os.startfile", "os.startfile/2",
        }):
            raise PermissionError(f"Offline probe denied {event}")

    sys.addaudithook(deny_external)
    try:
        # Exercise the restriction before relying on it as evidence.
        try:
            with socket.socket():
                pass
        except PermissionError as error:
            if "Offline probe denied socket." not in str(error):
                raise
        else:
            raise AssertionError("Socket restriction is inactive")
        runpy.run_path(str(probe), run_name="__main__")
        print(f"PLAYABLERELAY_SOCKET_DENIED_OK probe={probe.name}")
    finally:
        active = False


if __name__ == "__main__":
    run()
