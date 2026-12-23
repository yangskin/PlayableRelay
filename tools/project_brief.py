"""Review a revision of the creator's design and record explicit decisions in project Memory."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sys
from uuid import uuid4
from contextlib import contextmanager

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import package_directory
from run_sop import lookup, remember
from sop_definition import SopError
from task_memory import connect


SECTIONS = {
    "goal": ("Player goal", "玩家目标"),
    "loop": ("Player actions, core loop and feedback", "核心循环", "操作与反馈"),
    "scope": ("First iteration scope", "首版范围", "首版内容"),
    "acceptance": ("Observable acceptance and player entry point", "验收条件", "验收与试玩入口"),
}
ACTIONS = ("review-brief", "confirm-brief", "start-implementation")
CHECKS = {"environment", "project", "sdd", "skills", "memory", "gitService", "build", "editorMcp", "playtest"}


class BriefError(Exception):
    def __init__(self, code, message, recovery, retryable=False):
        super().__init__(message)
        self.problem = dict(code=code, message=message, recovery=recovery, retryable=retryable)


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require_ready(project):
    recovery = "Use verify-project -ProjectDirectory for this registered checkout. Reuse its bound SDD space."
    try:
        receipt = load_json(project / "Saved/PlayableRelay/environment-ready.json")
        state = load_json(project / ".playablerelay/project.json")
        checks = receipt["checks"]
        name = state.get("projectFile")
        if name:
            if not isinstance(name, str) or Path(name).name != name or Path(name).suffix.lower() != ".uproject":
                raise ValueError("Invalid registered projectFile")
            descriptor = project / name
        else:
            descriptor, = project.glob("*.uproject")
        dependencies = [
            ".playablerelay/runtime/relay.cmd", package_directory(project) / ".relay-complete",
            descriptor,
        ]
        required_checks = CHECKS - {"sdd"}
        if state.get("attached"):
            required_checks = required_checks - {"gitService"} | {"versionControl"}
        manifest = project / ".playablerelay/runtime/release-manifest.json"
        binding = project / "Saved/PlayableRelay/workspace.local.json"
        local = load_json(binding) if receipt.get("sddSpace") else {}
        sdd = receipt.get("sddSpace")
        valid = (
            receipt["status"] == "ready" and receipt["action"] == "verify-project"
            and receipt["nextAction"] is None
            and (not receipt.get("runtimeManifestSha256") or
                 hashlib.sha256(manifest.read_bytes()).hexdigest() == receipt["runtimeManifestSha256"].lower())
            and (not sdd or (local.get("projectId", state["id"]) == state["id"]
                             and (local["sddSpace"] == sdd or ("://" not in sdd and Path(local["sddSpace"]) == Path(sdd)))))
            and receipt["projectId"] == state["id"] and state["seeded"] is True
            and Path(receipt["projectDirectory"]).resolve() == project
            and receipt["hostName"].casefold() == os.environ.get("COMPUTERNAME", socket.gethostname()).casefold()
            and all(checks.get(key) == "passed" for key in required_checks)
            and checks.get("sdd") in ("passed", "client-readback")
            and ((project / ".playablerelay/mcp/stdio.json").is_file() or (project / ".codex/config.toml").is_file())
            and (not receipt.get("projectFile") or Path(receipt["projectFile"]).resolve() == descriptor.resolve())
            and all((project / relative).is_file() for relative in dependencies)
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        valid = False
    if not valid:
        raise BriefError("environment_required", "This host and checkout need a successful environment verification.", recovery)
    return state["id"], descriptor


@contextmanager
def board_lock(lock):
    # O_TEMPORARY releases the exclusive marker even on Windows process exit.
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_TEMPORARY', 0)
    fd = os.open(lock, flags)
    try:
        yield
    finally:
        os.close(fd)
        if not hasattr(os, 'O_TEMPORARY'):
            lock.unlink(missing_ok=True)


def plan_summary(project, project_id, digest, *, update=None):
    """Only summarize the current revision's bounded, creator-editable SDD block."""
    scope = f'{project_id[:16]}/{digest[:12]}'
    result = dict(scope=scope, status='check-plan')
    try:
        receipt = load_json(project / 'Saved/PlayableRelay/environment-ready.json')
        root = receipt.get('sddSpace')
        if not root or not re.fullmatch(r'[\w-]+', project_id):
            return result
        if '://' in root:
            return dict(result, status='check-online')
        base = Path(root)
        if not base.is_absolute():
            return result
        folder = base / ('game-' + project_id[:16])
        path = folder / 'tasks.md'
        if folder.resolve() != base.resolve() / folder.name or path.resolve() != folder.resolve() / path.name:
            return result
        with path.open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            return result
        original = raw.decode('utf-8').splitlines(keepends=True)
        lines = [s.strip() for s in raw.decode('utf-8-sig').splitlines()]
        start = f'<!-- relay:plan {digest} -->'
        if lines.count(start) != 1 or lines.count('<!-- /relay:plan -->') != 1:
            return result
        first = lines.index(start) + 1
        end = lines.index('<!-- /relay:plan -->', first)
        todo = []
        count = 0
        for index in range(first, end):
            line = lines[index]
            if line.startswith(('<!-- relay:plan ', '~~~', '```')):
                return result
            item = re.fullmatch(r'- \[([ xX])\]\s+(.+)', line)
            if item:
                count += 1
                if item[1] == ' ':
                    todo.append((index, item[2][:120]))
            elif line.startswith('Blocked:') and line[8:].strip():
                result['blocker'] = line[8:].strip()[:120]
        if not count:
            return result
        if todo:
            index, title = todo[0]
            key = hashlib.sha256(raw + str(index).encode()).hexdigest()[:16]
            result.update(status='open', remaining=len(todo), current=title, outcomeId=key)
        else:
            result.update(status='review-evidence', remaining=0)
        if update:
            outcome, record_id = update
            if not re.fullmatch(r'[\w.-]{1,160}', record_id):
                return dict(result, progress='check-record')
            proof = f'<!-- relay:evidence {outcome} {record_id} -->'
            if any(s.endswith(proof) and s.startswith('- [x] ') for s in lines[first:end]):
                return dict(result, progress='recorded')
            if not todo or key != outcome or path.is_symlink() or path.stat().st_nlink != 1:
                return dict(result, progress='check-plan')
            # Guard both the exact reviewed revision and the original editable text.
            # A second writer must re-read the board before attempting another item.
            lock = path.with_name('.relay-progress.lock')
            temporary = path.with_name('.relay-' + uuid4().hex + '.tmp')
            with board_lock(lock):
                try:
                    row = original[index].replace('- [ ]', '- [x]', 1)
                    body = row.rstrip('\r\n')
                    original[index] = body + ' ' + proof + row[len(body):]
                    data = ''.join(original).encode('utf-8')
                    if len(data) > 65536:
                        return dict(result, progress='check-plan')
                    temporary.write_bytes(data)
                    if path.read_bytes() != raw or read_brief(project)['briefSha256'] != digest:
                        return dict(result, progress='check-plan')
                    temporary.replace(path)
                    if path.read_bytes() != data:
                        return dict(result, progress='check-plan')
                finally:
                    temporary.unlink(missing_ok=True)
            return dict(plan_summary(project, project_id, digest), progress='recorded')
        return result
    except (BriefError, OSError, RuntimeError, TypeError, ValueError, AttributeError):
        return dict(result, progress='check-plan') if update else result


def refresh_plan(descriptor, binding, update=None):
    """A receipt can outlive its handle's design. Never silently switch scopes."""
    if not binding:
        return {}
    try:
        project_id, registered = require_ready(descriptor.parent)
        digest = read_brief(descriptor.parent)['briefSha256']
        if registered.resolve() == descriptor.resolve() and [project_id, digest] == binding:
            return {'plan': plan_summary(descriptor.parent, project_id, digest, update=update)}
    except (BriefError, OSError, ValueError):
        pass
    return {'plan': {'status': 'review-brief'}}


async def task_state(descriptor, invoke, binding=None):
    """Compact navigation only. Never authorize an edit from a history preview."""
    project = descriptor.parent
    if not (project / ".playablerelay/project.json").is_file():
        return None
    try:
        project_id, registered = require_ready(project)
    except BriefError:
        return {"setup": "unverified", "nextAction": "check-environment"}
    if registered.resolve() != descriptor.resolve():
        return {"setup": "mismatch", "nextAction": "check-project"}
    result = {"setup": "verified"}
    try:
        brief = read_brief(project)
        if brief["missingSections"]:
            return dict(result, design="draft", nextAction="review-brief")
        digest = brief["briefSha256"]
        task = "creator-design-" + project_id
        confirmed = await lookup(invoke, task, digest + "/confirm")
        started = confirmed and await lookup(invoke, task, digest + "/start")
        if read_brief(project)["briefSha256"] == digest:
            status, action = design_state(confirmed, started)
            if started and binding is not None:
                binding.extend((project_id, digest))
                result['plan'] = plan_summary(project, project_id, digest)
            return dict(result, design=status, nextAction=action)
    except (BriefError, SopError, OSError, ValueError, RuntimeError, KeyError, TypeError):
        pass
    return dict(result, design="unchecked", nextAction="review-brief")


def design_state(confirmed, started):
    if confirmed and started:
        return "implementation-started", "implement-approved-scope"
    return ("confirmed", "start-implementation") if confirmed else ("awaiting-confirmation", "confirm-brief")


def read_brief(project):
    path = project / "Design/GameBrief.md"
    if not path.is_file():
        raise BriefError("brief_missing", str(path), "Create Design/GameBrief.md using the seed's four design sections.")
    raw = path.read_bytes()
    content = raw.decode("utf-8-sig")
    sections = {}
    current = None
    for line in content.splitlines():
        if re.match(r"^##\s+", line):
            heading = line.lstrip("# ").strip()
            marker = re.search(r"<!--\s*relay:(goal|loop|scope|acceptance)\s*-->", heading)
            current = marker.group(1) if marker else next(
                (key for key, names in SECTIONS.items() if heading.casefold() in (name.casefold() for name in names)), None)
            if current in sections:
                raise BriefError("duplicate_section", current, "Keep one section for each design topic.")
            if current:
                sections[current] = []
        elif current:
            sections[current].append(line)
    missing = []
    for key in SECTIONS:
        body = re.sub(r"<!--.*?-->", "", "\n".join(sections.get(key, [])), flags=re.S).strip()
        if not re.search(r"[^\W_]", body) or re.fullmatch(r"[\s_*.\-\[\]<>]*(?:todo|tbd|placeholder|待定|待填写|待补充)[\s_*.\-\[\]<>]*", body, re.I):
            missing.append(key)
    return {"file": str(path), "briefSha256": hashlib.sha256(raw).hexdigest(), "content": content,
            "missingSections": missing}


async def process(project, action, request):
    if not isinstance(request, dict) or type(request.get("schema")) is not int or request["schema"] != 1 or request.get("action") != action:
        raise BriefError("invalid_request", "Request schema or action differs from the invoked action.", "Select a version 1 request for this exact action.")
    allowed = {"schema", "action"} if action == "review-brief" else {"schema", "action", "briefSha256", "creatorStatement"}
    if request.keys() - allowed:
        raise BriefError("invalid_request", "Unexpected request fields.", "Use only the fields listed in the project API.")
    project_id, descriptor = require_ready(project)
    brief = read_brief(project)
    result = {"schema": 1, "action": action, "projectId": project_id, **brief}
    if action == "review-brief" and brief["missingSections"]:
        return {**result, "status": "draft", "nextAction": "review-brief"}
    if brief["missingSections"]:
        raise BriefError("brief_incomplete", ", ".join(brief["missingSections"]), "Complete all four sections with the creator and review the resulting one-page design.")
    digest = brief["briefSha256"]
    if action != "review-brief":
        if request.get("briefSha256") != digest:
            raise BriefError("brief_revision_changed", "The submitted digest differs from the file.", "Review the current brief and obtain fresh creator approval for its digest.")
        statement = request.get("creatorStatement")
        if not isinstance(statement, str) or not statement.strip():
            raise BriefError("creator_statement_required", "The creator's decision is missing.", "Present the exact design and obtain the creator's explicit decision in their language.")
    task = "creator-design-" + project_id
    async with connect(descriptor) as invoke:
        confirmation = await lookup(invoke, task, digest + "/confirm")
        started = await lookup(invoke, task, digest + "/start")
        if action == "confirm-brief" and not confirmation:
            await remember(invoke, task, digest + "/confirm", {"briefSha256": digest,
                           "decision": "confirm-brief", "creatorStatement": statement.strip()}, kind="decision")
            confirmation = True
        if action == "start-implementation" and not confirmation:
            raise BriefError("brief_confirmation_required", "This design revision awaits confirmation.", "Have the creator confirm this design with confirm-brief before asking to start.")
        if action == "start-implementation" and not started:
            await remember(invoke, task, digest + "/start", {"briefSha256": digest,
                           "decision": "start-implementation", "creatorStatement": statement.strip()}, kind="decision")
            started = True
    if read_brief(project)["briefSha256"] != digest:
        raise BriefError("brief_revision_changed", "The file changed during review.", "Review the latest revision. Decisions are scoped to the digest they reference.")
    status, next_action = design_state(confirmation, started)
    if started:
        result['plan'] = plan_summary(project, project_id, digest)
    return {**result, "status": status, "nextAction": next_action, "memoryTask": task}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--action", required=True, choices=ACTIONS)
    parser.add_argument("--request", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(process(args.project.resolve(), args.action, load_json(args.request)))
    except Exception as exc:
        # The stdio transport's task groups also wrap application-level decisions.
        while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
            exc = exc.exceptions[0]
        if isinstance(exc, BriefError):
            problem = exc.problem
        elif isinstance(exc, SopError):
            problem = dict(code=exc.code, message=str(exc), recovery=exc.recovery, retryable=True)
        elif isinstance(exc, (UnicodeError, json.JSONDecodeError)):
            problem = dict(code="design_input_unreadable", message=str(exc), recovery="Check the UTF-8 design and request files.", retryable=False)
        else:
            problem = dict(code="project_memory_unavailable", message=str(exc),
                           recovery="Verify project paths, Memory MCP and the managed runtime, then retry the decision for this revision.", retryable=True)
    else:
        print(json.dumps(result, ensure_ascii=True))
        return 0
    print(json.dumps({"schema": 1, "action": args.action, "status": "failed", "problem": problem}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
