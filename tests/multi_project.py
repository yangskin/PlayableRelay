"""Verify two configured, built UE projects remain addressable at the same time."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from ue_mcp_client import call, connect


async def action(session, name, **params):
    schema = await call(session, "ue_actions_schema", {"action_id": name})
    assert schema.get("success"), schema
    result = await call(session, "ue_actions_run", {"action_id": name, "params": params})
    assert result.get("success"), result
    return result


async def verify(first, second, engine):
    assert first != second and first.is_file() and second.is_file()
    opened = []
    async with connect(first) as one, connect(second) as two:
        try:
            for session, project in ((one, first), (two, second)):
                response = await action(session, "project.open_editor", EngineRoot=str(engine), Mode="offscreen")
                opened.append((session, project, response["receipt"]))
            receipts = []
            for session, project, receipt in opened:
                identity = await action(session, "editor.get_project_identity")
                assert Path(identity["project_file"]).samefile(project) and identity["pid"] == receipt["pid"]
                snapshot = await action(session, "project.snapshot_asset_state", map=identity["editor_map"], include_lights=True)
                assert snapshot["receipt"]["status"] == "passed", snapshot
                receipts.append({**receipt, "identity": identity, "snapshot": snapshot["receipt"]["report"]})
            assert len({r["pid"] for r in receipts}) == len({r["port"] for r in receipts}) == 2
            return receipts
        finally:
            for session, project, receipt in reversed(opened):
                if receipt["status"] == "started":
                    identity = await action(session, "editor.get_project_identity")
                    assert Path(identity["project_file"]).samefile(project) and identity["pid"] == receipt["pid"]
                    await action(session, "editor.request_shutdown", expected_pid=receipt["pid"], force=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--engine", required=True, type=Path)
    opts = parser.parse_args()
    print(json.dumps(asyncio.run(verify(opts.first.resolve(), opts.second.resolve(), opts.engine.resolve())), indent=2))
