"""Run a declared Unreal workflow with durable receipts held by the project Memory MCP."""

import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sop_definition import IDENTIFIER, SopError, parse_sop
from task_memory import connect, record_body


def record_key(task, slot):
    return "RelaySop" + sha256(f"{task}/{slot}".encode()).hexdigest()


async def lookup(invoke, task, slot):
    key = record_key(task, slot)
    result = await invoke("memory_read", {"operation": "search_records", "query": key, "task_id": task})
    if not result.get("ok") and result.get("error") != "not_found":
        raise SopError("memory_read_failed", str(result.get("error")), "Restore project Memory MCP, then resume the same run.")
    found = None
    for hit in result.get("results", []):
        try:
            body = await record_body(invoke, hit["path"], hit["id"])
        except (KeyError, RuntimeError) as exc:
            raise SopError("memory_record_unreadable", key, "Read the complete matching memory record and repair its index.") from exc
        if body.split("\n", 1)[0] != key:
            continue
        for line in body.splitlines():
            if not line.startswith('{"key": "' + key + '"'):
                continue
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise SopError("memory_record_unreadable", key, "Restore the matching task record from project history.") from exc
            if obj.get("key") == key:
                if found is not None and obj != found:
                    raise SopError("memory_conflict", key, "Compare the conflicting task records before resuming.")
                found = obj
    return found


async def remember(invoke, task, slot, payload, *, kind):
    key = record_key(task, slot)
    event = {"key": key, **payload}
    existing = await lookup(invoke, task, slot)
    if existing is None:
        content = f"{key}\n\n```json\n{json.dumps(event, ensure_ascii=False)}\n```"
        response = await invoke("memory_write", {"operation": "record", "task_id": task, "record_kind": kind,
                                "scope": "project_shared", "content_markdown": content, "distill": False})
        if not response.get("ok"):
            raise SopError("memory_write_failed", str(response.get("error")), "Restore Memory MCP. Retry with the same task and inputs.")
        existing = await lookup(invoke, task, slot)
    if existing != event:
        raise SopError("memory_receipt_mismatch", slot, "Check the saved record and retry using its original task name.")


@contextmanager
def run_lock(folder):
    import msvcrt

    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "run.lock").open("a+b") as file:
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise SopError("task_busy", "Another local client is running this task.", "Poll sop-status and retry when it releases the task.") from exc
        try:
            yield
        finally:
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def revision(project, recorded=None, outputs=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(project.parent), *args], text=True, encoding="utf-8").strip()

    inputs = ("Source", "Content", "Config", "Plugins", "Design", "Build", "Platforms",
              "Resources", "Shaders", "Art", "Prototype", "Tools", "Editor", project.name)
    dirty = git("status", "--porcelain", "--untracked-files=normal", "--", *inputs)
    if dirty:
        # On Windows, a restored file can retain an M status even when its staged,
        # working and committed bytes agree. Check content, staged edits and new files.
        changes = set(git("diff", "--name-only", "HEAD", "--", *inputs).splitlines())
        changes.update(git("diff", "--cached", "--name-only", "HEAD", "--", *inputs).splitlines())
        changes.update(git("ls-files", "--others", "--exclude-standard", "--", *inputs).splitlines())
        for name, expected in (outputs or {}).items():
            if name in changes and evidence_hash(project, name) == expected:
                changes.remove(name)
        if changes:
            raise SopError("project_changes_unsaved", "Pending game files:\n" + "\n".join(sorted(changes)[:20]),
                           "Inspect the changes, save the intended revision, then start its SOP.")
    head = git("rev-parse", "--verify", "HEAD")
    if recorded and recorded != head:
        # Shipping project_shared records through Git creates a new HEAD even when
        # the committed game and the commands building it are byte-for-byte identical.
        changed = git("diff", "--name-only", recorded, head, "--", ".",
                      ":(exclude)memory-bank/**", ":(exclude).playablerelay/memory/**")
        if changed:
            raise SopError("revision_changed", recorded,
                           "Resume in the saved revision or start a new task for this version.")
    return recorded or head


async def last_attempt(invoke, task, step_id):
    """Find the last immutable, consecutively numbered failure for this step."""
    async def get(number):
        return await lookup(invoke, task, f"attempt/{step_id}/{number}")

    low, high = 0, 1
    record = None
    while entry := await get(high):
        low, record = high, entry
        high *= 2
    while high - low > 1:
        middle = (low + high) // 2
        entry = await get(middle)
        if entry:
            low, record = middle, entry
        else:
            high = middle
    return low, record


def check_delivery(archive, commit, project_name):
    try:
        return inspect_delivery(archive, commit, project_name)
    except (OSError, ValueError, BadZipFile, KeyError) as exc:
        raise SopError("delivery_damaged", f"{archive.name}: {exc}",
                       "Restore the recorded ZIP by SHA-256, or build another delivery under a new task name.") from exc


def inspect_delivery(archive, commit, project_name):
    with ZipFile(archive) as bundle:
        manifest = json.loads(bundle.read("playtest-manifest.json"))
        if manifest.get("revision") != commit or manifest.get("project") != project_name:
            raise SopError("delivery_conflict", archive.name, "Choose another task name to keep both deliveries.")
        files = manifest["files"]
        expected = {*files, "PLAYTEST.md", "playtest-manifest.json"}
        if set(bundle.namelist()) != expected or len(bundle.namelist()) != len(expected):
            raise ValueError("Unexpected ZIP contents")
        if manifest["launcher"] not in files or not any(name.endswith(".pak") for name in files):
            raise ValueError("Missing cooked game")
        for name, digest in {**files, "PLAYTEST.md": manifest["controlsSha256"]}.items():
            with bundle.open(name) as source:
                if file_digest(source, "sha256").hexdigest() != digest:
                    raise ValueError(f"Hash mismatch for {name}")
    with archive.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def evidence_hash(project, relative):
    path = (project.parent / relative).resolve()
    if not path.is_relative_to(project.parent) or not path.is_file():
        raise SopError("evidence_missing", relative, "Retrieve the referenced evidence from the original checkout, or rerun under a new task name.")
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def verify_receipt(project, commit, evidence):
    for field in ("log", "automation", "screenshot"):
        if field in evidence and evidence_hash(project, evidence[field]) != evidence.get(field + "Sha256"):
            raise SopError("evidence_changed", evidence[field], "Restore this evidence by its recorded SHA-256 or open a new run.")
    if "archive" in evidence:
        path = (project.parent / evidence["archive"]).resolve()
        if not path.is_relative_to(project.parent) or not path.is_file():
            raise SopError("delivery_missing", evidence["archive"], "Retrieve the recorded ZIP or build a new version under a new task name.")
        if check_delivery(path, commit, project.stem) != evidence["sha256"]:
            raise SopError("delivery_changed", evidence["archive"], "Restore the recorded version by SHA-256.")


def run_step(project, folder, commit, step):
    action, options = step["action"], step["options"]
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    deploy = Path(__file__).resolve().parents[1] / "scripts/deploy.ps1"
    args = [str(powershell), "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(deploy),
            action, "-Project", str(project)]
    names = {"test-name": "-TestName", "name": "-Name", "map": "-Map", "controls": "-ControlsFile"}
    if "request" in options:
        request = (project.parent / options["request"]).resolve()
        if not request.is_relative_to(project.parent) or not request.is_file():
            raise SopError("request_missing", str(request), "Supply a JSON request file in the project.")
        args = [sys.executable, "-I", str(deploy.parents[1] / "tools/ue_mcp_client.py"),
                "--project", str(project), "--action", "project." + action.replace("-", "_"), "--args-file", str(request)]
    else:
        for option, value in options.items():
            args.extend([names[option], value])
    archive = folder / (step["id"] + "-" + commit[:12] + ".zip")
    if action == "package-playtest":
        args.extend(["-Revision", commit, "-Destination", str(archive)])
        if archive.exists():
            return {"archive": archive.relative_to(project.parent).as_posix(), "sha256": check_delivery(archive, commit, project.stem)}
    log = folder / f"{step['id']}-{uuid4().hex[:12]}.log"
    with log.open("wb") as out:
        process = subprocess.run(args, stdout=out, stderr=subprocess.STDOUT, cwd=project.parent)
    relative = log.relative_to(project.parent).as_posix()
    if process.returncode:
        raise SopError(action.replace("-", "_") + "_failed", relative, "Read this attempt log, correct the reported cause, then repeat sop-run.")
    text = log.read_text("utf-8-sig", errors="replace")
    evidence = {"log": relative}
    if action == "reimport-static-mesh":
        try:
            result = json.loads(text)
            receipt = result["receipt"]
            if not result["success"] or receipt["status"] != "passed":
                raise ValueError("Missing successful reimport receipt")
            inputs = json.loads(request.read_text("utf-8-sig"))
            # Only the exact project packages owned by this step may be dirty on resume.
            paths = [project.parent / "Content" / (inputs[key].removeprefix("/Game/") + ext)
                     for key, kind in (("destination", ".uasset"), ("map", ".umap"))
                     for ext in (kind, ".uexp", ".ubulk", ".uptnl")]
            evidence["outputs"] = {p.relative_to(project.parent).as_posix(): evidence_hash(project, p.relative_to(project.parent))
                                   for p in paths if p.is_file()}
        except (KeyError, ValueError, TypeError, OSError) as exc:
            raise SopError("asset_receipt_invalid", relative, "Check the reimport receipt before continuing.") from exc
    if action == "find-object" and "OBJECT_LOOKUP status=found " not in text:
        raise SopError("object_not_unique", relative, "Inspect the saved candidates and provide an unambiguous object name in a new SOP version.")
    if action == "test":
        marker = re.search(r"^PLAY_VERIFIED report=(.+?) screenshot=(.+)$", text, re.MULTILINE)
        if marker:
            paths = marker.groups()
        else:
            try:
                receipt = json.loads(text.strip().splitlines()[-1])
                if receipt["status"] != "passed" or receipt["test"] != options["test-name"]:
                    raise ValueError("Unexpected named test result")
                paths = (receipt["report"], receipt.get("screenshot"))
            except (IndexError, KeyError, ValueError, TypeError):
                paths = ()
        if not paths:
            raise SopError("play_evidence_missing", relative, "Inspect the editor Automation report before retrying.")
        for name, item in zip(("automation", "screenshot"), paths):
            if not item:
                continue
            path = Path(item.strip()).resolve(strict=True)
            evidence[name] = path.relative_to(project.parent).as_posix()
    if action == "package-playtest":
        evidence.update(archive=archive.relative_to(project.parent).as_posix(), sha256=check_delivery(archive, commit, project.stem))
    for field in ("log", "automation", "screenshot"):
        if field in evidence:
            evidence[field + "Sha256"] = evidence_hash(project, evidence[field])
    return evidence


async def execute(args):
    source = args.file.read_text("utf-8-sig") if args.file else None
    definition = parse_sop(source) if source is not None else None
    if args.action == "validate":
        if definition is None:
            raise ValueError("Pass --file to validate a Lisp SOP.")
        return {"status": "valid", **definition}
    if not args.project or not args.task or not IDENTIFIER.fullmatch(args.task):
        raise ValueError("Supply a .uproject and a lowercase task id (letters, digits and hyphens).")
    project = args.project.resolve(strict=True)
    folder = project.parent / "Saved/PlayableRelay/SopRuns" / args.task
    async with connect(project) as invoke:
        with run_lock(folder):
            header = await lookup(invoke, args.task, "definition")
            if header is None:
                if args.action != "run" or definition is None:
                    raise SopError("sop_not_registered", args.task, "Start sop-run with this task and its -SopFile.")
                commit = revision(project)
                await remember(invoke, args.task, "definition", {"source": source, "revision": commit}, kind="procedure")
            else:
                if source is not None and header["source"] != source:
                    raise SopError("sop_definition_changed", args.task, "Resume without -SopFile, or start the new definition under a new task.")
                source, commit = header["source"], header["revision"]
                definition = parse_sop(source)
            completed = []
            outputs = {}
            for step in definition["steps"]:
                receipt = await lookup(invoke, args.task, "passed/" + step["id"])
                if receipt:
                    verify_receipt(project, commit, receipt["evidence"])
                    outputs.update(receipt["evidence"].get("outputs", {}))
                    completed.append({"step": step["id"], "evidence": receipt["evidence"]})
                    continue
                if args.action == "status":
                    pending = {"status": "pending", "task": args.task, "revision": commit, "completed": completed, "next": step}
                    _, previous = await last_attempt(invoke, args.task, step["id"])
                    if previous:
                        pending["lastFailure"] = {field: value for field, value in previous.items() if field != "key"}
                    return pending
                try:
                    revision(project, commit, outputs)
                    if step["action"] == "package-playtest" and outputs:
                        revision(project, commit)  # Delivery packages are built from committed game content.
                    evidence = run_step(project, folder, commit, step)
                    outputs.update(evidence.get("outputs", {}))
                except SopError as exc:
                    index, _ = await last_attempt(invoke, args.task, step["id"])
                    number = index + 1
                    await remember(invoke, args.task, f"attempt/{step['id']}/{number}", {
                        "attempt": number, "step": step["id"], "action": step["action"],
                        "code": exc.code, "detail": str(exc), "recovery": exc.recovery,
                        "utc": datetime.now(timezone.utc).isoformat(),
                    }, kind="incident")
                    raise
                await remember(invoke, args.task, "passed/" + step["id"], {"step": step["id"], "evidence": evidence},
                               kind="validation_result")
                completed.append({"step": step["id"], "evidence": evidence})
            finished = await lookup(invoke, args.task, "completion")
            if not finished:
                if args.action == "status":
                    return {"status": "pending", "task": args.task, "revision": commit, "completed": completed, "next": "publish-checkpoint"}
                checkpoint = await invoke("memory_write", {"operation": "checkpoint", "task_id": args.task, "task_phase": "task_done"})
                if not checkpoint.get("ok"):
                    raise SopError("memory_checkpoint_failed", str(checkpoint.get("error")), "Retry sop-run to publish the verified completion.")
                await remember(invoke, args.task, "completion", {"revision": commit, "steps": len(completed)}, kind="handoff")
            return {"status": "complete", "task": args.task, "revision": commit, "completed": completed}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "run", "status"))
    parser.add_argument("--file", type=Path)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--task")
    args = parser.parse_args()
    try:
        result = asyncio.run(execute(args))
    except Exception as exc:
        # The MCP SDK wraps exceptions raised inside its stdio session in task groups.
        leaves = [exc]
        while any(isinstance(error, BaseExceptionGroup) for error in leaves):
            leaves = [leaf for error in leaves for leaf in (error.exceptions if isinstance(error, BaseExceptionGroup) else (error,))]
        problem = next((leaf for leaf in leaves if isinstance(leaf, SopError)), leaves[0])
        code = getattr(problem, "code", "sop_runtime_error")
        print(json.dumps({"status": "failed", "task": args.task, "errorCode": code,
                          "retryable": code == "task_busy", "detail": str(problem),
                          "recovery": getattr(problem, "recovery", "Check inputs and project Memory MCP, then retry.")}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps(result, ensure_ascii=False))
