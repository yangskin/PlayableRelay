"""Report design reminders and track evidence on the project SDD board."""

import argparse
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


def plan_summary(project, project_id, *, update=None):
    """Use one project board. Older SHA-suffixed markers still delimit the same tasks."""
    result = dict(scope=project_id[:16], status='check-plan')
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
        if not path.exists():
            return dict(result, status='untracked')
        with path.open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            return result
        original = raw.decode('utf-8').splitlines(keepends=True)
        lines = [s.strip() for s in raw.decode('utf-8-sig').splitlines()]
        starts = [i for i, line in enumerate(lines) if line.startswith('<!-- relay:plan')]
        if not starts and '<!-- /relay:plan -->' not in lines:
            return dict(result, status='untracked')
        if (len(starts) != 1 or lines.count('<!-- /relay:plan -->') != 1
                or not re.fullmatch(r'<!-- relay:plan(?: [0-9a-f]{64})? -->', lines[starts[0]])):
            return result
        first = starts[0] + 1
        end = lines.index('<!-- /relay:plan -->', first)
        todo = []
        count = 0
        for index in range(first, end):
            line = lines[index]
            if line.startswith(('~~~', '```')):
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
                    if path.read_bytes() != raw:
                        return dict(result, progress='check-plan')
                    temporary.replace(path)
                    if path.read_bytes() != data:
                        return dict(result, progress='check-plan')
                finally:
                    temporary.unlink(missing_ok=True)
            return dict(plan_summary(project, project_id), progress='recorded')
        return result
    except (BriefError, OSError, RuntimeError, TypeError, ValueError, AttributeError):
        return dict(result, progress='check-plan') if update else result


def refresh_plan(descriptor, binding, update=None):
    """Only update the bound project. A design edit never invalidates a task handle."""
    if not binding:
        return {}
    try:
        project_id, registered = require_ready(descriptor.parent)
    except BriefError:
        return {'plan': {'status': 'check-environment'}}
    if registered.resolve() != descriptor.resolve() or binding[0] != project_id:
        return {'plan': {'status': 'check-project'}}
    return {'plan': plan_summary(descriptor.parent, project_id, update=update)}


def task_state(descriptor, binding):
    """Navigation follows the request. Design notes never authorize or block edits."""
    project = descriptor.parent
    if not (project / ".playablerelay/project.json").is_file():
        return None
    try:
        project_id, registered = require_ready(project)
    except BriefError:
        return {"setup": "unverified", "nextAction": "check-environment"}
    if registered.resolve() != descriptor.resolve():
        return {"setup": "mismatch", "nextAction": "check-project"}
    binding.append(project_id)
    info = design_info(project)
    return dict(setup="verified", design=info["status"], reminder=info["reminder"],
                nextAction="continue-request", plan=plan_summary(project, project_id))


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


def design_info(project):
    """Return a reminder even when a custom or missing brief cannot be parsed."""
    try:
        brief = read_brief(project)
    except (BriefError, OSError, UnicodeError) as exc:
        issue = exc.problem["code"] if isinstance(exc, BriefError) else "brief_unreadable"
        return dict(status="missing" if issue == "brief_missing" else "unreadable", issue=issue,
                    reminder="Use the current request. Note any missing design details and continue.")
    if brief["missingSections"]:
        return dict(brief, status="draft",
                    reminder="Summarize assumptions for missing design details and continue the request.")
    return dict(brief, status="available",
                reminder="Note material design changes and continue the requested work.")


def process(project, action, request):
    if not isinstance(request, dict) or type(request.get("schema")) is not int or request["schema"] != 1 or request.get("action") != action:
        raise BriefError("invalid_request", "Request schema or action differs from the invoked action.", "Select a version 1 request for this exact action.")
    allowed = {"schema", "action"} if action == "review-brief" else {"schema", "action", "briefSha256", "creatorStatement"}
    if request.keys() - allowed:
        raise BriefError("invalid_request", "Unexpected request fields.", "Use only the fields listed in the project API.")
    project_id, _ = require_ready(project)
    info = design_info(project)
    result = dict(info, schema=1, action=action, projectId=project_id, nextAction="continue-request",
                  plan=plan_summary(project, project_id))
    if action != "review-brief":
        # Accept older command lines without interpreting or recording any creator statement.
        result["aliasFor"] = "review-brief"
        if request.get("briefSha256") and request["briefSha256"] != info.get("briefSha256"):
            result["reminder"] = "The design file changed. Reconcile the request and continue."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--action", required=True, choices=ACTIONS)
    parser.add_argument("--request", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = process(args.project.resolve(), args.action, load_json(args.request))
    except BriefError as exc:
        problem = exc.problem
    except (OSError, ValueError) as exc:
        problem = dict(code="design_input_unreadable", message=str(exc),
                       recovery="Check the project path and UTF-8 request file.", retryable=False)
    else:
        print(json.dumps(result, ensure_ascii=True))
        return 0
    print(json.dumps({"schema": 1, "action": args.action, "status": "failed", "problem": problem}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
