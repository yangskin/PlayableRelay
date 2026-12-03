"""Exercise the installed project MCP and released scripts inside a network-isolated AppContainer."""
import asyncio
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from uuid import uuid4


def network_control():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    security.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    security.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                             wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    token = wintypes.HANDLE()
    if not security.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())

    def first_dword(kind):
        size = wintypes.DWORD()
        security.GetTokenInformation(token, kind, None, 0, ctypes.byref(size))
        buffer = ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token, kind, buffer, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        return int.from_bytes(buffer.raw[:4], "little")

    observations = {}
    for name, peer in json.loads(Path("peers.json").read_text()).items():
        try:
            with socket.create_connection(peer, timeout=4):
                observations[name] = "connected"
        except TimeoutError:
            observations[name] = "timeout"
        except OSError as exc:
            observations[name] = exc.winerror
    return {"appContainer": first_dword(29), "capabilities": first_dword(30), "probes": observations}


async def read_cube():
    from asyncio import windows_utils
    # CPython 3.11 defaults to the global pipe namespace. AppContainers use LOCAL.
    def local_pipe_name(*, prefix):
        namespace = "\\\\.\\pipe\\"
        if not prefix.startswith(namespace):
            raise ValueError("Unexpected asyncio pipe namespace")
        return namespace + "LOCAL\\" + prefix[len(namespace):] + uuid4().hex

    windows_utils.tempfile = SimpleNamespace(mktemp=local_pipe_name)
    sys.path.insert(0, str(Path("game/.playablerelay/runtime/tools").resolve()))
    from ue_mcp_client import connect, call
    action = "project.find_object"
    async with connect(Path("game/RelaySeed.uproject")) as session:
        schema = await call(session, "ue_actions_schema", {"action_id": action})
        if not schema.get("success") or schema.get("id") != action:
            raise RuntimeError("Project object-lookup schema is unavailable")
        params = json.loads(Path("lookup-request.json").read_text(encoding="utf-8"))
        result = await call(session, "ue_actions_run", {"action_id": action, "params": params})
        Path("mcp-result.json").write_text(json.dumps(result), encoding="utf-8")
        if not result.get("success") or result.get("exitCode") != 0:
            raise RuntimeError("Project object lookup failed. Inspect mcp-result.json and the editor log.")


if __name__ == "__main__":
    if sys.argv[1] == "network":
        facts = network_control()
        print(json.dumps(facts), flush=True)
        if sys.argv[2] == "sandbox":
            sys.exit(0 if facts["appContainer"] == 1 and facts["capabilities"] == 0
                     and facts["probes"]["external"] == 10013
                     and facts["probes"]["local"] in (10013, "timeout") else 1)
        sys.exit(0 if facts["appContainer"] == 0 and all(v == "connected" for v in facts["probes"].values()) else 1)
    if sys.argv[1] != "editor":
        raise SystemExit("Expected network or editor")
    asyncio.run(read_cube())
