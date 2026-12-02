"""Exercise the upstream MCP servers through their actual stdio protocol."""
import asyncio
import json
import os
import sys
import tomllib
from pathlib import Path

packages, launcher, memory, editor, python, project, mode = sys.argv[1:]
sys.path.insert(0, packages)
sys.path[:0] = [os.path.join(packages, "win32"), os.path.join(packages, "win32", "lib")]
if hasattr(os, "add_dll_directory"):
    _dll_directory = os.add_dll_directory(os.path.join(packages, "pywin32_system32"))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


config_path = Path(project).parent / ".codex" / "config.toml"
with config_path.open("rb") as file:
    config = tomllib.load(file)["mcp_servers"]


async def invoke(server_name, tool, arguments):
    env = dict(os.environ, PYTHONUTF8="1", MEMORY_MCP_NO_AUTO_REPAIR="1", MEMORY_MCP_NO_FALLBACK_SERVER="1")
    entry = config[server_name]
    env.update(entry.get("env", {}))
    server = StdioServerParameters(command=entry["command"], args=entry.get("args", []), env=env)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)
            if result.isError:
                raise RuntimeError(str(result))
            text = "\n".join(item.text for item in result.content if item.type == "text")
            return text


async def main():
    if mode == "containment":
        result = await invoke("project-memory-mcp", "memory_read", {"operation": "get", "path": "../relay-outside-probe.txt"})
        data = json.loads(result)
        if data.get("ok") or data.get("error") != "path_not_allowed":
            raise RuntimeError("Out-of-project path was not rejected: " + result)
        print("LONG_PATH_CONTAINMENT_OK", flush=True)
        return
    marker = "PlayableRelayMCPProjectDecision20261202"
    content = marker + "\n\n开发前阅读已确认的设计文档和工程约定；保留创作者手调值，修改前先核对现有工程状态。"
    async def search():
        raw = await invoke("project-memory-mcp", "memory_read", {"operation": "search_records", "query": marker})
        data = json.loads(raw)
        if data.get("error") == "not_found":
            return []
        if not data.get("ok"):
            raise RuntimeError(raw)
        return [row for row in data.get("results", []) if row.get("record_kind") == "decision" and marker in (row.get("snippet", "") + row.get("title", ""))]
    records = await search()
    if not records:
        result = await invoke("project-memory-mcp", "memory_write", {
            "operation": "record", "content_markdown": content, "record_kind": "decision", "scope": "project_shared", "author": "playablerelay"
        })
        if not json.loads(result).get("ok"):
            raise RuntimeError(result)
    records = await search()
    if not records:
        raise RuntimeError("Project decision was not found by a fresh MCP process")
    print("MEMORY_MCP_DECISION_ROUNDTRIP_OK id=" + str(records[0]["id"]), flush=True)
    if mode == "memory":
        return
    result = await invoke("ue-editor-mcp", "ue_actions_run", {"action_id": "editor.get_actors", "params": {}})
    parsed = json.loads(result)
    if not parsed.get("success"):
        raise RuntimeError("UE actor query failed: " + result)
    actors = parsed.get("actors") or parsed.get("data", {}).get("actors")
    if not actors:
        raise RuntimeError("UE query returned no instance objects: " + result)
    print("UE_MCP_ACTOR_QUERY_OK " + result, flush=True)


asyncio.run(main())
