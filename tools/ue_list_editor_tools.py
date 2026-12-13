"""Inspect the local Epic Unreal MCP catalog without changing project state."""
import argparse
import hashlib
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
    with urllib.request.urlopen(req, timeout=45) as response:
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


def json_content(reply):
    result = reply.get("result", {})
    if "error" in reply or result.get("isError"):
        raise ValueError(str(reply.get("error") or result.get("content"))[:500])
    if result.get("structuredContent"):
        return result["structuredContent"]
    content = "".join(item["text"] for item in result.get("content", []) if item["type"] == "text")
    return json.loads(content)


def toolset_names(reply):
    result = reply["result"]
    if result.get("structuredContent"):
        entries = result["structuredContent"]["toolsets"]
        names = [item["name"] if isinstance(item, dict) else item for item in entries]
    else:
        names = [line[2:].split(":", 1)[0].strip()
                 for block in result["content"] if block["type"] == "text"
                 for line in block["text"].splitlines() if line.startswith("- ")]
    # Descriptions contain their own bullets such as "- Node:", "- Graph:" and "- Pin:".
    return list(dict.fromkeys(name for name in names
                              if re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", name)))


def discover_toolsets(invoke, result, deadline):
    # Python toolsets can register after the first successful list, while the
    # editor is still starting. Never assume a particular plugin set or count.
    samples = result["toolsetSamples"] = []
    previous = None
    while True:
        catalog = result["toolsetsResponse"] = invoke("list_toolsets", {})
        if "error" in catalog or catalog.get("result", {}).get("isError"):
            raise RuntimeError("list_toolsets failed; see toolsetsResponse")
        names = result["toolsetNames"] = toolset_names(catalog)
        samples.append(len(names))
        if names and set(names) == previous:
            return names
        if time.monotonic() + 2 > deadline:
            raise RuntimeError("Native toolset list did not stabilize before the startup deadline")
        previous = set(names)
        time.sleep(2)


LOCAL_READS = {
    "PluginToolset.PluginToolset.ListEnabledPlugins": {},
    "ConfigSettingsToolset.ConfigSettingsToolset.ListContainers": {},
    "DataflowEditor.DataflowScriptingSubsystem.ListDataflowAssetClasses": {},
    "UMGEditor.WidgetBlueprintEditorSubsystem.ListWidgetClasses": {},
    "SceneCaptureToolset.SceneCaptureToolset.ListWorlds": {},
    "PCGToolset.PCGToolset.ListNativeNodes": {},
    "PerfToolset.StatsToolset.ListStatGroups": {},
    "PerfToolset.MemoryToolset.GetProcessMemory": {},
}
FAB_READS = {
    "FabToolset.FabToolset.SearchFabListings": {"Keywords": "trees", "bFreeOnly": True, "Count": 3},
    "FabToolset.FabToolset.SearchFabSellers": {"SellerName": "Quixel", "Count": 3},
}


def read_arguments(tool, args):
    annotations = tool.get("annotations", {})
    if annotations.get("accessMode") != "read" or annotations.get("readOnlyHint", True) is not True:
        raise ValueError("Expected a read-only tool")
    schema = tool["inputSchema"]
    if schema.get("type") != "object":
        raise ValueError("Expected an object input schema")
    properties = schema.get("properties", {})
    # UE can expose reflected C++ parameters as snake_case, dropping the bool prefix.
    values = {}
    for name, value in args.items():
        aliases = [name.lower()]
        if isinstance(value, bool):
            aliases.append(name[1:].lower())
        keys = [k for k in properties if k.replace("_", "").lower() in aliases]
        if len(keys) != 1:
            raise ValueError(f"Expected exactly one parameter for {name}")
        key = keys[0]
        expected = {str: "string", bool: "boolean", int: "integer"}[type(value)]
        if properties[key].get("type") != expected:
            raise ValueError(f"Unexpected parameter type for {key}")
        values[key] = value
    if set(schema.get("required", [])) - values.keys():
        raise ValueError("Missing required arguments")
    return values


def summarize_read(name, payload):
    if isinstance(payload, dict):
        for field in ("return_value", "ReturnValue", "returnValue"):
            if field in payload:
                payload = payload[field]
                break
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not payload or not isinstance(payload, (dict, list)):
        raise ValueError("Empty or invalid tool response")
    if isinstance(payload, dict) and ("error" in payload or payload.get("success") is False):
        raise ValueError(str(payload.get("error", "Tool failed"))[:300])
    if name in FAB_READS:
        rows = payload.get("results") if isinstance(payload, dict) else None
        key = "listingId" if name.endswith("Listings") else "sellerId"
        if not isinstance(rows, list) or not 1 <= len(rows) <= 3 or not all(
                isinstance(row, dict) and row.get(key) and
                (key != "listingId" or row.get("free") is True) for row in rows):
            raise ValueError("Expected up to three public Fab matches with identifiers")
        return {"matches": len(rows), "idField": key}
    if name.endswith("GetProcessMemory"):
        if not isinstance(payload, dict) or payload.get("usedPhysicalBytes", 0) <= 0:
            raise ValueError("Missing process memory measurement")
        return {"fields": sorted(payload)}
    if not isinstance(payload, list):
        raise ValueError("Expected a nonempty list")
    return {"items": len(payload)}


def run_probes(descriptions, mode, invoke):
    # Only these fixed queries are allowed, even if a plugin advertises other read tools.
    probes = {}
    for name, args in (LOCAL_READS | (FAB_READS if mode == "fab-public" else {})).items():
        group, leaf = name.rsplit(".", 1)
        record = probes[name] = {"status": "unavailable"}
        try:
            tools = descriptions.get(group, {}).get("tools", [])
            matches = [tool for tool in tools if tool.get("name") in (leaf, name)]
            if len(matches) != 1:
                raise ValueError("Missing or ambiguous tool schema")
            params = read_arguments(matches[0], args)
            record.update(status="failed", arguments=params)
            reply = invoke("call_tool", {"toolset_name": group, "tool_name": leaf, "arguments": params})
            record["sha256"] = hashlib.sha256(json.dumps(reply, sort_keys=True).encode()).hexdigest()
            record.update(summarize_read(name, json_content(reply)), status="passed")
        except (KeyError, ValueError, TypeError, OSError) as exc:
            record["error"] = str(exc)[:500]
    return probes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--probe", choices=("local", "fab-public"))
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
                 "-nullrhi", "-NoLiveCoding", "-stdout", "-ModelContextProtocolStartServer",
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
            instance = initial["result"].get("_meta", {}).get("com.epicgames.unrealengine/instance")
            if instance and (instance.get("processId") != process.pid or
                             pathlib.Path(instance["projectFile"]).resolve() != project):
                raise RuntimeError("Native MCP replied for a different editor or project")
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
            ident = 2

            def invoke(name, arguments):
                nonlocal ident
                if name not in names:
                    raise ValueError(f"Native MCP does not advertise {name}")
                ident += 1
                return read_catalog_tool(url, session, name, arguments, ident, deadline, result["slowTaskRetries"])

            sets = discover_toolsets(invoke, result, deadline)
            details = result["toolsetDetails"] = invoke("describe_toolsets",
                                                        {"toolset_names": sets, "include_schemas": True})
            described = json_content(details)
            descriptions = described["toolsets"]
            result["describedToolsets"] = sorted(descriptions)
            result["toolsetCount"] = len(descriptions)
            result["toolsetCounts"] = {key: len(group["tools"]) for key, group in descriptions.items()}
            result["nativeToolCount"] = sum(result["toolsetCounts"].values())
            if described.get("errors") or set(sets) != descriptions.keys():
                raise RuntimeError("Incomplete toolset descriptions; see toolsetDetails")
            if args.probe:
                probes = result["probes"] = run_probes(descriptions, args.probe, invoke)
                if any(item["status"] != "passed" for item in probes.values()):
                    raise RuntimeError("One or more read-only probes failed; see probes")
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
        "toolsetCount": result.get("toolsetCount", 0),
        "nativeToolCount": result.get("nativeToolCount"), "probes": result.get("probes"),
        "report": str(report), "error": result.get("error"),
    }, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
