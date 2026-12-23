"""Resolve a C++ use to its declaration with clangd and a UBT compile database."""

import argparse
import atexit
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from threading import Lock, Thread, Timer
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import url2pathname


def find_clangd(name="clangd"):
    executable = shutil.which(name)
    if executable or name != "clangd":
        return executable
    programs = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    candidates = [programs / "LLVM/bin/clangd.exe"]
    installer = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if installer.is_file():
        result = subprocess.run([str(installer), "-all", "-products", "*", "-property", "installationPath", "-utf8"],
                                capture_output=True, encoding="utf-8-sig", timeout=15)
        candidates.extend(Path(line) / "VC/Tools/Llvm/x64/bin/clangd.exe" for line in result.stdout.splitlines() if line.strip())
    return next((str(path) for path in candidates if path.is_file()), None)


def read_messages(pipe, inbox):
    try:
        while True:
            headers = {}
            while line := pipe.readline():
                if not line.strip():
                    break
                key, value = line.decode("ascii").split(":", 1)
                headers[key.lower()] = value.strip()
            if not line:
                return
            inbox.put(json.loads(pipe.read(int(headers["content-length"]))))
    except (OSError, ValueError, KeyError) as exc:
        inbox.put(exc)
    finally:
        inbox.put(None)


def send(pipe, message):
    data = json.dumps({"jsonrpc": "2.0", **message}).encode()
    pipe.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    pipe.flush()


def response(inbox, pipe, request_id, deadline):
    while True:
        try:
            message = inbox.get(timeout=max(0, deadline - monotonic()))
        except Empty as exc:
            raise TimeoutError("clangd did not resolve the request in time") from exc
        if message is None or isinstance(message, Exception):
            raise RuntimeError(f"clangd exited before answering: {message}")
        if "method" in message:
            if "id" in message:
                send(pipe, {"id": message["id"], "result": None})
            continue
        if message.get("id") == request_id:
            if "error" in message:
                raise RuntimeError(str(message["error"]))
            return message["result"]


class Session:
    """One open document per stdio host. No indexing service or shared port."""
    def __init__(self, key, source, command):
        self.key = key
        self.uri = source.as_uri()
        self.content = None
        self.sequence = 1
        self.inbox = Queue()
        self.version = subprocess.run([command[0], "--version"], capture_output=True, text=True,
                                      check=True, timeout=15).stdout.splitlines()[0]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def definition(self, source, content, line, column, deadline):
        pipe = self.process.stdin
        if self.content is None:
            Thread(target=read_messages, args=(self.process.stdout, self.inbox), daemon=True).start()
            send(pipe, {"id": 1, "method": "initialize", "params": {
                "processId": os.getpid(), "rootUri": source.parent.as_uri(), "capabilities": {}}})
            response(self.inbox, pipe, 1, deadline)
            send(pipe, {"method": "initialized", "params": {}})
            send(pipe, {"method": "textDocument/didOpen", "params": {"textDocument": {
                "uri": self.uri, "languageId": "cpp", "version": 1, "text": content}}})
        elif self.content != content:
            send(pipe, {"method": "textDocument/didChange", "params": {
                "textDocument": {"uri": self.uri, "version": self.sequence},
                "contentChanges": [{"text": content}]}})
        self.content = content
        self.sequence += 1
        send(pipe, {"id": self.sequence, "method": "textDocument/definition", "params": {
            "textDocument": {"uri": self.uri}, "position": {"line": line, "character": column}}})
        return response(self.inbox, pipe, self.sequence, deadline) or []

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=5)
        self.process.stdin.close()
        self.process.stdout.close()


_lock = Lock()
_active = _timer = None


def discard():
    global _active, _timer
    if _timer:
        _timer.cancel()
        _timer = None
    if _active:
        old, _active = _active, None
        old.close()


@atexit.register
def expire(session=None, sequence=None):
    with _lock:
        if session is None or (session is _active and sequence == session.sequence):
            discard()


def locate(args):
    global _active, _timer
    start = monotonic()
    source = args.file.resolve(strict=True)
    database = (args.compile_db / "compile_commands.json").resolve(strict=True)
    content = source.read_text("utf-8-sig")
    lines = content.splitlines()
    if not 0 < args.line <= len(lines):
        raise ValueError("Use a one-based source line within this file.")
    line = lines[args.line - 1]
    if not args.symbol or line.count(args.symbol) != 1:
        raise ValueError("The selected line must contain exactly one occurrence of the requested symbol.")
    utf16_column = len(line[:line.index(args.symbol)].encode("utf-16-le")) // 2
    executable = find_clangd(args.clangd)
    if not executable:
        raise FileNotFoundError("Install LLVM clangd or the Visual Studio C++ Clang tools, then retry.")
    command = [executable, f"--compile-commands-dir={database.parent}", "--background-index=0", "--log=error"]
    epoch = getattr(args, "session_key", None)
    key = (epoch, executable, Path(executable).stat().st_mtime_ns, source, database)
    with _lock:
        reuse = bool(epoch and _active and _active.key == key and _active.process.poll() is None)
        if not reuse:
            discard()
            _active = Session(key, source, command)
        if _timer:
            _timer.cancel()
        try:
            version = _active.version
            found = _active.definition(source, content, args.line-1, utf16_column, monotonic()+args.timeout)
            if epoch:
                _timer = Timer(90, expire, args=(_active, _active.sequence))
                _timer.daemon = True
                _timer.start()
            else:
                discard()
        except BaseException:
            discard()
            raise
    locations = []
    for match in ([found] if isinstance(found, dict) else found):
        target_uri = urlsplit(match["uri"])
        if target_uri.scheme != "file":
            continue
        pathname = ("//" + target_uri.netloc if target_uri.netloc else "") + target_uri.path
        target = Path(url2pathname(pathname)).resolve(strict=True)
        locations.append({"file": str(target), "line": match["range"]["start"]["line"] + 1})
    if not locations:
        raise ValueError("No declaration found. Regenerate the database for this module and verify the source line.")
    return {"status": "found", "symbol": args.symbol, "file": str(source), "line": args.line,
            "clangd": executable, "version": version, "database": str(database), "locations": locations,
            "sessionReused": reuse, "lookupSeconds": round(monotonic()-start, 3)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--line", type=int, required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--compile-db", type=Path, required=True)
    parser.add_argument("--clangd", default="clangd")
    parser.add_argument("--timeout", type=int, default=240)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(locate(parser.parse_args()), ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "failed", "code": "cpp_navigation_failed", "detail": str(exc),
                          "recovery": "Check the source location, clangd and the UE target compile_commands.json."},
                         ensure_ascii=False))
        sys.exit(1)
