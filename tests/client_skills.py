"""Test the released client files outside the checkout on Windows."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_client_skills import CATALOG, PLUGIN, SKILL, SOURCE, VERSION, build_clients


def run(args, *, env=None, cwd=None, success=True):
    result = subprocess.run([str(arg) for arg in args], capture_output=True, env=env,
                            cwd=cwd, timeout=160)
    output = result.stdout.decode("utf-8-sig", errors="replace")
    if (result.returncode == 0) != success:
        raise AssertionError(f"{args[0]} returned {result.returncode}: {output} {result.stderr[-1500:]!r}")
    return output


def discover_codex_skill(executable, env, work, project_skills=None):
    process = subprocess.Popen([executable, "app-server"], cwd=work, env=env, text=True,
                               encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
    messages = Queue()

    def read_messages():
        for line in process.stdout:
            messages.put(json.loads(line))

    def send(message):
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    def response(request_id):
        while True:
            message = messages.get(timeout=30)
            if message.get("id") == request_id:
                return message["result"]

    reader = Thread(target=read_messages, daemon=True)
    reader.start()
    try:
        send({"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "playablerelay-qa", "version": VERSION}}})
        response(1)
        send({"method": "initialized", "params": {}})
        send({"id": 2, "method": "skills/list", "params": {"cwds": [str(work)], "forceReload": True}})
        enabled = [skill for result in response(2)["data"] for skill in result["skills"] if skill["enabled"]]
        if project_skills is None:
            assert sum(s["name"] == f"{PLUGIN}:{SKILL}" for s in enabled) == 1
        else:
            for path in project_skills:
                assert any(s["name"] == path.parent.name and Path(s["path"]).samefile(path)
                           for s in enabled), f"Missing project skill: {path}"
    finally:
        process.terminate()
        process.wait(timeout=15)
        reader.join(timeout=5)
        process.stdin.close()
        process.stdout.close()


def check_clients(archives, work, claude, codex):
    pin = json.loads((SOURCE / "release.json").read_text())
    catalog = work / "catalog"
    for kind, prefix in (("workbuddy", SKILL), ("claude-skill", SKILL),
                         ("chatgpt-plugin", f"skills/{SKILL}"),
                         ("client-catalog", f"plugins/{PLUGIN}/skills/{SKILL}")):
        with ZipFile(archives / f"playablerelay-{kind}-{VERSION}.zip") as bundle:
            assert bundle.testzip() is None
            assert [n for n in bundle.namelist() if n.endswith("SKILL.md")] == [f"{prefix}/SKILL.md"]
            skill = bundle.read(f"{prefix}/SKILL.md").decode()
            assert skill.startswith("---\n") and f"name: {SKILL}\n" in skill
            if kind == "workbuddy":
                for key in ("name", "display_name", "display_name_en", "description", "description_zh",
                            "description_en", "version", "author"):
                    assert any(line.startswith(key + ": ") for line in skill.split("---\n")[1].splitlines()), key
            assert hashlib.sha256(bundle.read(f"{prefix}/assets/{pin['archive']}")).hexdigest() == pin["sha256"]
            if kind == "chatgpt-plugin":
                manifest = json.loads(bundle.read("plugin.json"))
                assert manifest["extensions"]["com.openai"]["onboardingSkill"] == f"./{prefix}/SKILL.md"
                bundle.extractall(work / "chatgpt")
            if kind == "client-catalog":
                bundle.extractall(catalog)

    windows = Path(os.environ["SystemRoot"]) / "System32"
    environment = dict(os.environ, LOCALAPPDATA=str(work / "local"), PATH=str(windows))
    ps = windows / "WindowsPowerShell/v1.0/powershell.exe"
    entry = work / "chatgpt/skills" / SKILL / "scripts/start-project.ps1"
    project = work / "My Game"
    args = [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", entry,
            "-ProjectDirectory", project, "-SddSpace", "Design/SDD"]
    request = work / "request.json"
    for content in ({"schema": 1, "action": "remove-environment"},
                    [{"schema": 1, "action": "plan-project"}],
                    {"schema": True, "action": "plan-project"},
                    {"schema": "1", "action": "plan-project"},
                    {"schema": 1, "action": "plan-project", "command": "ignored"}):
        request.write_text(json.dumps(content), encoding="utf-8")
        failed = json.loads(run([*args, "-RequestFile", request], env=environment, success=False))
        assert failed["code"] == "INVALID_REQUEST", failed
    request.write_text('{"schema":1,"action":"plan-project"}', encoding="utf-8")
    for arguments in (["-Action", "plan-project"], ["-RequestFile", request]):
        planned = json.loads(run([*args, *arguments], env=environment))
        assert planned["status"] == "planned", planned
        returned_path = Path(planned["projectDirectory"])
        # A fresh project does not exist yet. Windows may expand an 8.3 TEMP
        # alias in its receipt; check the real parent and the new leaf name.
        assert returned_path.parent.samefile(project.parent) and returned_path.name == project.name, (returned_path, project)
        assert planned["nextAction"] == "provision-project" and not project.exists()
    asset = entry.parents[1] / "assets" / pin["archive"]
    with asset.open("ab") as file:
        file.write(b"unexpected")
    assert json.loads(run([*args, "-RequestFile", request], env=environment, success=False))["code"] == "HASH_MISMATCH"
    plugin_id = f"{PLUGIN}@{CATALOG}"
    results = ["four-zip-layouts", "market-fields", "runtime-pin", "restricted-path",
               "windows-handoff", "invalid-requests", "repeat-plan", "tampered-archive"]
    if codex:
        home = work / "codex"
        home.mkdir()
        env = dict(os.environ, CODEX_HOME=str(home))
        run([codex, "plugin", "marketplace", "add", catalog, "--json"], env=env, cwd=work)
        added = json.loads(run([codex, "plugin", "add", plugin_id, "--json"], env=env, cwd=work))
        assert (Path(added["installedPath"]) / f"skills/{SKILL}/SKILL.md").is_file()
        listing = json.loads(run([codex, "plugin", "list", "-m", CATALOG, "--json"], env=env, cwd=work))
        assert any(p["pluginId"] == plugin_id and p["enabled"] for p in listing["installed"])
        discover_codex_skill(codex, env, work)
        results.extend(["codex-marketplace-install", "codex-skill-discovery"])
    if claude:
        env = dict(os.environ, CLAUDE_CONFIG_DIR=str(work / "claude"), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        for command in (["validate", catalog], ["validate", catalog / f"plugins/{PLUGIN}"],
                        ["marketplace", "add", catalog], ["install", plugin_id]):
            run([claude, "plugin", *command], env=env, cwd=work)
        assert SKILL in run([claude, "plugin", "details", plugin_id], env=env, cwd=work)
        results.append("claude-code-skill-discovery")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=ROOT / "dist/clients")
    parser.add_argument("--init-archive", type=Path)
    parser.add_argument("--claude", help="Optional native Claude Code executable")
    parser.add_argument("--codex", help="Optional native Codex executable")
    parser.add_argument("--project", type=Path, help="Check native Codex skill discovery in this deployed game")
    args = parser.parse_args()
    pin = json.loads((SOURCE / "release.json").read_text())
    with TemporaryDirectory(prefix="relay-clients-") as temp:
        work = Path(temp)
        for copy in build_clients(args.init_archive or ROOT / "dist/skills" / pin["archive"], work / "rebuild"):
            assert copy.read_bytes() == (args.archives / copy.name).read_bytes(), copy.name
        assert (work / "rebuild/SHA256SUMS").read_bytes() == (args.archives / "SHA256SUMS").read_bytes()
        passed = check_clients(args.archives, work, args.claude, args.codex)
        if args.project:
            if not args.codex:
                parser.error("--project requires --codex")
            project = args.project.resolve(strict=True)
            skills = sorted((project / ".agents/skills").glob("unreal-*/SKILL.md"))
            assert any(path.parent.name == "unreal-project-sync" for path in skills)
            profile = work / "project-codex"
            profile.mkdir()
            discover_codex_skill(args.codex, dict(os.environ, CODEX_HOME=str(profile)), project, skills)
            passed.append("codex-project-skills-discovery")
        print(json.dumps({"status": "passed", "checks": ["reproducible-build", *passed]}))
