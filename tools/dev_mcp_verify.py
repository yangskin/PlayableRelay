"""Exercise the upstream MCP servers through their actual stdio protocol."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task_memory import PROJECT_READINESS_BODY, TASK_READINESS_BODY
from project_mcp_session import extended_path

packages, launcher, memory, editor, python, project, mode = sys.argv[1:]
sys.path.insert(0, packages)
sys.path[:0] = [os.path.join(packages, "win32"), os.path.join(packages, "win32", "lib")]
if hasattr(os, "add_dll_directory"):
    _dll_directory = os.add_dll_directory(os.path.join(packages, "pywin32_system32"))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import project_servers
config = project_servers(Path(project).parent)


@asynccontextmanager
async def open_session(server_name):
    env = dict(os.environ, PYTHONUTF8="1", MEMORY_MCP_NO_AUTO_REPAIR="1", MEMORY_MCP_NO_FALLBACK_SERVER="1")
    entry = config[server_name]
    env.update(entry.get("env", {}))
    server = StdioServerParameters(command=entry["command"], args=entry.get("args", []), env=env)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            initialized = await session.initialize()
            if server_name == "project-memory-mcp":
                instructions = initialized.instructions or ""
                required = ('task_context', 'context_token', 'task_id', 'memory_write(operation="record")',
                            'read the record back', 'memory_write(operation="checkpoint")')
                if not all(term in instructions for term in required):
                    raise RuntimeError("The Memory MCP initialization response lacks the task write instructions.")
            async def call(tool, arguments):
                result = await session.call_tool(tool, arguments)
                if result.isError:
                    raise RuntimeError(str(result))
                text = "\n".join(item.text for item in result.content if item.type == "text")
                return json.loads(text)
            yield call


async def invoke(server_name, tool, arguments):
    async with open_session(server_name) as call:
        return await call(tool, arguments)


async def main():
    if mode == "editor-session":
        # Keep the owning stdio server alive until the Editor has been verified
        # and, where the installed action supports it, safely closed.
        async with open_session("ue-editor-mcp") as call:
            opened = None
            try:
                for action in ('project.open_editor', 'editor.get_project_identity', 'editor.get_actors',
                               'project.native_status', 'project.native_schema', 'project.native_call'):
                    schema = await call("ue_actions_schema", {"action_id": action})
                    if not schema.get("success"):
                        raise RuntimeError("Required editor action unavailable: " + action)
                result = await call("ue_actions_run", {"action_id": "project.open_editor", "params": {
                    "EngineRoot": os.environ["RELAY_VERIFY_ENGINE_ROOT"], "Mode": "offscreen"}})
                if not result.get("success") or result.get("exitCode") != 0:
                    raise RuntimeError("Editor startup failed: " + str(result))
                opened = json.loads(result["stdout"])
                if opened.get("status") not in ("started", "reused") or not opened.get("pid"):
                    raise RuntimeError("Editor startup returned no process identity")
                identity = await call("ue_actions_run", {"action_id": "editor.get_project_identity", "params": {}})
                pid = identity.get("pid") or identity.get("data", {}).get("pid")
                if not identity.get("success") or pid != opened["pid"]:
                    raise RuntimeError("MCP identity does not match the listening editor")
                parsed = await call("ue_actions_run", {"action_id": "editor.get_actors", "params": {}})
                if not parsed.get("success") or not (parsed.get("actors") or parsed.get("data", {}).get("actors")):
                    raise RuntimeError("UE actor query returned no instances: " + str(parsed))
                print("UE_MCP_ACTOR_QUERY_OK " + json.dumps(parsed, ensure_ascii=False), flush=True)
                # Query the same live editor. Fab setup only reads schemas.
                status = await call('ue_actions_run', {'action_id': 'project.native_status', 'params': {}})
                if not status.get('success') or status.get('pid') != pid or status.get('missingFab'):
                    raise RuntimeError('Epic MCP / FabToolset verification failed: ' + str(status))
                tool = 'SceneCaptureToolset.SceneCaptureToolset.ListWorlds'
                schema = await call('ue_actions_run', {'action_id':'project.native_schema', 'params':{'tool':tool}})
                if not schema.get('success') or schema['schema']['annotations']['accessMode'] != 'read':
                    raise RuntimeError('Epic world schema is unavailable: ' + str(schema))
                worlds = await call('ue_actions_run', {'action_id':'project.native_call', 'params':{'tool':tool}})
                if (not worlds.get('success') or worlds.get('provider') != 'epic-unreal-mcp'
                        or worlds.get('pid') != pid or not worlds.get('nativeResult')):
                    raise RuntimeError('Epic world inspection failed: ' + str(worlds))
                status.update(verifiedRead=tool, fabAccess='schema-only')
                print('UE_NATIVE_MCP_OK ' + json.dumps(status), flush=True)
            finally:
                if opened and opened.get("status") == "started":
                    reason = "safe_shutdown_refused_or_unavailable"
                    try:
                        schema = await call("ue_actions_schema", {"action_id": "editor.request_shutdown"})
                        props = schema.get("input_schema", {}).get("properties", {})
                        if not schema.get("success") or not {"expected_pid", "force"} <= props.keys():
                            raise RuntimeError("Identity-guarded shutdown unavailable")
                        identity = await call("ue_actions_run", {"action_id": "editor.get_project_identity", "params": {}})
                        pid = identity.get("pid") or identity.get("data", {}).get("pid")
                        if not identity.get("success") or pid != opened["pid"]:
                            raise RuntimeError("Editor identity changed")
                        closed = await call("ue_actions_run", {"action_id": "editor.request_shutdown", "params": {
                            "expected_pid": pid, "force": False}})
                        if not closed.get("success"):
                            raise RuntimeError("Editor shutdown refused")
                        reason = "shutdown_requested_check_log_for_cancellation"
                    except Exception:
                        pass
                    print("UE_MCP_EDITOR_CLEANUP pid=" + str(opened["pid"]) + " status=" + reason, flush=True)
        return
    if mode == "containment":
        data = await invoke("project-memory-mcp", "memory_read", {"operation": "get", "path": "../relay-outside-probe.txt"})
        if data.get("ok") or data.get("error") != "path_not_allowed":
            raise RuntimeError("Out-of-project path was not rejected: " + str(data))
        print("LONG_PATH_CONTAINMENT_OK", flush=True)
        return

    content = PROJECT_READINESS_BODY

    async def search(call, body, task_id=None):
        query = body.splitlines()[0]
        arguments = {"operation": "search_records", "query": query}
        if task_id:
            arguments["task_id"] = task_id
        data = await call("memory_read", arguments)
        if data.get("error") == "not_found":
            return []
        if not data.get("ok"):
            raise RuntimeError("Memory record search failed: " + str(data.get("error")))
        for row in data.get("results", []):
            if query not in (row.get("snippet", "") + row.get("title", "")):
                continue
            page = await call("memory_read", {"operation": "get", "path": row["path"], "record_id": row["id"]})
            if not page.get("ok"):
                raise RuntimeError("Cannot verify Memory readiness ID: " + str(page.get("error")))
            if (page.get("record_id") == row["id"] and page.get("content") == body
                    and page["next_line"] is None and not page.get("response_truncated") and not page["truncated"]
                    and (page.get("record_task_id") == task_id if task_id else page.get("record_author") == "playablerelay")):
                return [row]
        return []

    # One service process handles setup. A second independent process verifies readback.
    async with open_session("project-memory-mcp") as call:
        records = await search(call, content)
        if not records:
            result = await call("memory_write", {"operation": "record", "content_markdown": content,
                "record_kind": "decision", "scope": "project_shared", "author": "playablerelay", "distill": False})
            if not result.get("ok"):
                raise RuntimeError("Project decision write failed: " + str(result.get("error")))
        context = await call("memory_read", {"operation": "task_context", "agent_id": "playablerelay",
            "client_session_id": "playablerelay-readiness", "user_goal": "Verify project task memory readiness",
            "include_task_brief": False, "brief_use_llm": False})
        if not context.get("ok") or not context.get("context_token") or not context.get("task_id"):
            raise RuntimeError("Memory task context unavailable: " + str(context.get("error")))
        task_id = context["task_id"]
        if not await search(call, TASK_READINESS_BODY, task_id):
            written = await call("memory_write", {"operation": "record", "context_token": context["context_token"],
                "task_id": task_id, "record_kind": "decision", "scope": "project_shared", "distill": False,
                "content_markdown": TASK_READINESS_BODY})
            if not written.get("ok"):
                raise RuntimeError("Task record write failed: " + str(written.get("error")))
        checkpoint = await call("memory_write", {"operation": "checkpoint", "context_token": context["context_token"],
            "task_id": task_id, "task_phase": "implementation"})
        if not checkpoint.get("ok"):
            raise RuntimeError("Task checkpoint failed: " + str(checkpoint.get("error")))

    async with open_session("project-memory-mcp") as readback:
        records = await search(readback, content)
        tasks = await search(readback, TASK_READINESS_BODY, task_id)
    if not records:
        raise RuntimeError("Project decision was not found by a fresh MCP process")
    if not tasks:
        raise RuntimeError("Task-attributed record was not found by a fresh Memory MCP process")
    proofs = extended_path(Path(project).parent / ".playablerelay/mcp/readiness")
    proofs.mkdir(exist_ok=True)
    for row in (records[0], tasks[0]):
        rid = row["id"]
        if not rid.isascii() or not rid.replace("_", "").isalnum():
            raise ValueError("Invalid readiness record ID")
        (proofs / rid).touch(exist_ok=True)
    print("MEMORY_MCP_DECISION_ROUNDTRIP_OK id=" + str(records[0]["id"]), flush=True)
    print("MEMORY_MCP_INSTRUCTIONS_OK task_context record checkpoint readback", flush=True)
    print("MEMORY_MCP_TASK_READY task=" + task_id + " id=" + str(tasks[0]["id"]), flush=True)
    if mode == "memory":
        return
    parsed = await invoke("ue-editor-mcp", "ue_actions_run", {"action_id": "editor.get_actors", "params": {}})
    if not parsed.get("success"):
        raise RuntimeError("UE actor query failed: " + str(parsed))
    actors = parsed.get("actors") or parsed.get("data", {}).get("actors")
    if not actors:
        raise RuntimeError("UE query returned no instance objects: " + str(parsed))
    print("UE_MCP_ACTOR_QUERY_OK " + json.dumps(parsed, ensure_ascii=False), flush=True)


asyncio.run(main())
