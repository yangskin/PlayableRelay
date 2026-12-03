"""Inspect the local Epic Unreal MCP catalog without changing project state."""
import argparse
import json
import os
import pathlib
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request


def request(url, method, params=None, ident=None, session=None):
    body = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        body["params"] = params
    if ident is not None:
        body["id"] = ident
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as response:
        raw = response.read().decode("utf-8")
        if response.headers.get("Content-Type", "").startswith("text/event-stream"):
            raw = "\n".join(line[5:].strip() for line in raw.splitlines() if line.startswith("data:"))
        return (json.loads(raw) if raw.strip() else {}, response.headers.get("Mcp-Session-Id"))


def read_catalog_tool(url, session, name, arguments, ident, deadline, retries):
    """An editor slow task temporarily blocks both list_toolsets and describe_toolsets."""
    while True:
        reply, _ = request(url, "tools/call", {"name": name, "arguments": arguments}, ident, session)
        result = reply.get("result", {})
        messages = [item.get("text", "") for item in result.get("content", []) if item.get("type") == "text"]
        if not result.get("isError") or not any("slow task" in msg.lower() for msg in messages):
            return reply
        if time.monotonic() >= deadline:
            return reply
        retries[name] = retries.get(name, 0) + 1
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--startup-timeout", type=float, default=600)
    args = parser.parse_args()
    if args.startup_timeout <= 0:
        parser.error("--startup-timeout must be positive")

    project = pathlib.Path(args.project).resolve()
    engine = pathlib.Path(args.engine).resolve()
    editor = engine / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    report = pathlib.Path(args.report).resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    log = report.with_suffix(".editor.log")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/mcp"
    result = {
        "status": "failed", "project": str(project), "engineRoot": str(engine),
        "editor": str(editor), "url": url, "editorLog": str(log), "tools": [], "slowTaskRetries": {},
    }
    process = None
    try:
        with log.open("w", encoding="utf-8") as stream:
            process = subprocess.Popen(
                [str(editor), str(project), "-unattended", "-nosplash", "-nosound",
                 "-nullrhi", "-NoLiveCoding", "-ModelContextProtocolStartServer",
                 f"-ModelContextProtocolPort={port}"],
                stdout=stream, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            deadline = time.monotonic() + args.startup_timeout
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f"Editor exited {process.returncode}; inspect {log}")
                try:
                    listeners = subprocess.check_output(
                        [str(pathlib.Path(os.environ["SystemRoot"]) / "System32/netstat.exe"), "-ano", "-p", "tcp"],
                        text=True, stderr=subprocess.DEVNULL,
                    )
                    owners = []
                    for line in listeners.splitlines():
                        fields = line.split()
                        if len(fields) >= 5 and fields[0] == "TCP" and fields[3] == "LISTENING" and fields[1].rsplit(":", 1)[-1] == str(port):
                            owners.append(int(fields[4]))
                    if owners and any(owner != process.pid for owner in owners):
                        raise RuntimeError(f"MCP port {port} belongs to another process")
                    if not owners:
                        raise OSError("Editor listener not ready")
                    initial, session = request(
                        url, "initialize",
                        {"protocolVersion": "2025-03-26", "capabilities": {},
                         "clientInfo": {"name": "RelayToolsInspection", "version": "1"}},
                        1,
                    )
                    break
                except (OSError, urllib.error.URLError):
                    if time.monotonic() > deadline:
                        raise RuntimeError(f"MCP server did not start; inspect {log}")
                    time.sleep(1)

            result["initialize"] = initial
            if "error" in initial or not session:
                raise RuntimeError("MCP initialize failed or omitted its session ID")
            request(url, "notifications/initialized", session=session)
            result["protocolVersion"] = initial["result"]["protocolVersion"]
            cursor = None
            while True:
                page, _ = request(url, "tools/list", {"cursor": cursor} if cursor else {}, 2, session)
                if "error" in page:
                    raise RuntimeError(f"tools/list failed: {page}")
                result["tools"].extend(page["result"].get("tools", []))
                cursor = page["result"].get("nextCursor")
                if not cursor:
                    break
            result["toolCount"] = len(result["tools"])
            names = {item["name"] for item in result["tools"]}
            if "list_toolsets" in names:
                catalog = read_catalog_tool(url, session, "list_toolsets", {}, 3, deadline, result["slowTaskRetries"])
                result["toolsetsResponse"] = catalog
                if "error" in catalog or catalog.get("result", {}).get("isError"):
                    raise RuntimeError("list_toolsets failed; see toolsetsResponse")
                content = catalog["result"]
                items = content.get("structuredContent")
                if items:
                    sets = items.get("toolsets", [])
                    set_names = list(sets) if isinstance(sets, dict) else [
                        item.get("name") if isinstance(item, dict) else item for item in sets
                    ]
                else:
                    texts = [item.get("text", "") for item in content.get("content", []) if item.get("type") == "text"]
                    set_names = [
                        line[2:].split(":", 1)[0].strip()
                        for text in texts for line in text.splitlines() if line.startswith("- ")
                    ]
                set_names = [
                    name for name in set_names
                    if name and re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", name)
                ]
                result["toolsetNames"] = set_names
                prefixes = (
                    "EditorToolset.", "BlueprintToolsets.", "AutomationTestToolset.",
                    "NiagaraToolsets.", "SceneCaptureToolset.",
                    "editor_toolset.toolsets.blueprint", "editor_toolset.toolsets.python_scripting",
                )
                selected = [name for name in set_names if name.startswith(prefixes)]
                result["describedToolsets"] = selected
                if selected:
                    details = read_catalog_tool(url, session, "describe_toolsets",
                        {"toolset_names": selected, "include_schemas": True}, 4, deadline, result["slowTaskRetries"])
                    result["toolsetDetails"] = details
                    if "error" in details or details.get("result", {}).get("isError"):
                        raise RuntimeError("describe_toolsets failed; see toolsetDetails")
                    texts = [
                        item.get("text", "") for item in details["result"].get("content", [])
                        if item.get("type") == "text"
                    ]
                    described = json.loads("".join(texts))
                    if described.get("errors"):
                        raise RuntimeError(f"Toolset descriptions failed: {list(described['errors'])}")
            result["status"] = "ok"
    except Exception as exc:
        result["error"] = str(exc)
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": result["status"], "toolCount": len(result["tools"]),
        "report": str(report), "error": result.get("error"),
    }, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
