"""Resolve a C++ use to its declaration with clangd and a UBT compile database."""

import argparse
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from threading import Thread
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


def locate(args):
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
    version = subprocess.run([executable, "--version"], capture_output=True, text=True, check=True, timeout=15).stdout.splitlines()[0]
    uri = source.as_uri()
    command = [executable, f"--compile-commands-dir={database.parent}", "--background-index=0", "--log=error"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr) as process:
        inbox = Queue()
        Thread(target=read_messages, args=(process.stdout, inbox), daemon=True).start()
        deadline = monotonic() + args.timeout
        try:
            send(process.stdin, {"id": 1, "method": "initialize", "params": {
                "processId": None, "rootUri": source.parent.as_uri(), "capabilities": {}}})
            response(inbox, process.stdin, 1, deadline)
            send(process.stdin, {"method": "initialized", "params": {}})
            send(process.stdin, {"method": "textDocument/didOpen", "params": {"textDocument": {
                "uri": uri, "languageId": "cpp", "version": 1, "text": content}}})
            send(process.stdin, {"id": 2, "method": "textDocument/definition", "params": {
                "textDocument": {"uri": uri}, "position": {"line": args.line - 1, "character": utf16_column}}})
            found = response(inbox, process.stdin, 2, deadline) or []
            send(process.stdin, {"id": 3, "method": "shutdown", "params": None})
            response(inbox, process.stdin, 3, deadline)
            send(process.stdin, {"method": "exit"})
            process.wait(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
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
            "clangd": executable, "version": version, "database": str(database), "locations": locations}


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
