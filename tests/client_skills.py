"""Test the released client files outside the checkout on Windows."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
from queue import Queue
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from threading import Thread
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_client_skills import (CATALOG, LISTING, PLUGIN, SKILL, SOURCE, VERSION,
                                   build_clients, check_workbuddy_resources)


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


def check_workbuddy_pin(archives, wb_version):
    upload = archives / f"playablerelay-workbuddy-{wb_version}.zip"
    release = f"https://github.com/yangskin/PlayableRelay/releases/download/clients-v{wb_version}"
    url = f"{release}/{upload.name}"
    digest = hashlib.sha256(upload.read_bytes()).hexdigest()
    assert digest == LISTING["workbuddySha256"], f"Check the standalone skill digest for {upload.name}"
    guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
    if url not in guide:
        # A pre-publication candidate must leave the public installer on its last released pin.
        candidate = (ROOT / "clients/marketplace.md").read_text(encoding="utf-8")
        assert upload.name in candidate
        return "workbuddy-candidate-digest"
    for path in ("README.md", "clients/marketplace.md", "INSTALL.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert f"]({url})" in text, f"{path} must link to {url}"
        if path == "INSTALL.md":
            paragraph = next(p for p in text.split("\n\n") if url in p)
            assert f"]({release}/SHA256SUMS)" in paragraph, f"{path} must link to {release}/SHA256SUMS"
            assert re.findall(r"`([0-9a-f]{64})`", paragraph) == [digest], (
                f"{path} must pin the SHA-256 of {upload.name} to {digest}")
    return "workbuddy-public-download-pin"


def check_marketplace(archives, version, wb_version):
    import yaml

    listing = json.loads((ROOT / "clients/marketplace.json").read_text(encoding="utf-8"))
    upload = archives / f"playablerelay-workbuddy-{wb_version}.zip"
    assert upload.stat().st_size <= 3_000_000
    with ZipFile(upload) as bundle:
        assert all(name.startswith(f"{SKILL}/") for name in bundle.namelist())
        front = yaml.safe_load(bundle.read(f"{SKILL}/SKILL.md").decode().split("---\n")[1])
        assert front["name"] == SKILL and front["version"] == wb_version
        assert front["display_name"] == listing["displayNameZh"]
        for key in ("display_name", "display_name_en", "description", "description_zh", "description_en", "author"):
            assert isinstance(front[key], str) and front[key].strip(), key
        for language, suffix in (("zh", "Zh"), ("en", "En")):
            examples = front[f"examples_{language}"]
            assert examples == listing[f"examples{suffix}"] and len(set(examples)) == 3
            assert all(isinstance(example, str) and example.strip() for example in examples)
            description = front[f"description_{language}"]
            assert description == listing["descriptionZh" if language == "zh" else "description"]
            for text in [front["description"], description, *examples]:
                assert not re.search(r"\b\d+\.\d+", text), text
        for alias in ("UE", "Unreal", "虚幻"):
            assert alias in front["description"] and any(alias in s for s in front["examples_zh"])
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = (ROOT / "clients/marketplace.md").read_text(encoding="utf-8")
        assert front["display_name"] in readme and front["display_name"] in guide
        assert front["description_en"] in readme
        for phrase in (front["description_zh"], *front["examples_zh"]):
            assert phrase in readme and phrase in guide, phrase
        assert upload.name in guide
    with ZipFile(archives / f"playablerelay-chatgpt-plugin-{version}.zip") as bundle:
        manifest = json.loads(bundle.read("plugin.json"))
        assert manifest["version"] == version and manifest["name"] == PLUGIN
        extension = manifest["extensions"]["com.openai"]
        assert extension["requires_local_executor"] is True
        interface = extension["interface"]
        assert interface["developerName"] == front["author"] == manifest["author"]["name"]
        assert interface["displayName"] == front["display_name_en"]
        assert isinstance(interface["capabilities"], list) and interface["category"] == "Developer Tools"
        assert interface["defaultPrompt"] == front["examples_en"]
        assert 1 <= len(interface["defaultPrompt"]) <= 3
        assert all(0 < len(p) <= 128 and len(p.splitlines()) == 1 for p in interface["defaultPrompt"])
        for field, limit in (("displayName", 30), ("shortDescription", 30),
                             ("longDescription", 4000), ("developerName", 80)):
            assert 0 < len(interface[field].strip()) <= limit, field
        for field in ("logo", "composerIcon"):
            icon = ElementTree.fromstring(bundle.read(interface[field].removeprefix("./")))
            assert icon.tag == "{http://www.w3.org/2000/svg}svg"
            assert 48 <= int(icon.attrib["width"]) == int(icon.attrib["height"])
        ui = yaml.safe_load(bundle.read(f"skills/{SKILL}/agents/openai.yaml"))["interface"]
        assert ui["display_name"] == interface["displayName"]
        assert 25 <= len(ui["short_description"]) <= 64 and f"${SKILL}" in ui["default_prompt"]
        with ZipFile(archives / f"playablerelay-client-catalog-{version}.zip") as catalog:
            base = f"plugins/{PLUGIN}/"
            for name in bundle.namelist():
                assert catalog.read(base + name) == bundle.read(name), name
            codex = json.loads(catalog.read(base + ".codex-plugin/plugin.json"))
            assert codex["requires_local_executor"] is True and codex["interface"] == interface


def check_workbuddy_init(args, work, environment, pin):
    skill = work / "workbuddy" / SKILL
    members = {p.relative_to(skill).as_posix(): p.read_bytes() for p in skill.rglob("*") if p.is_file()}
    check_workbuddy_resources(members)
    for missing in ("scripts/initialize.ps1", "references/missing.md", "AGENTS.md", "Design/GameBrief.md",
                    "unreal-gameplay", "unreal-asset-naming", "unreal-project-sync"):
        broken = dict(members)
        if missing in broken:
            del broken[missing]
        else:
            broken["SKILL.md"] += f"\nSee [guide]({missing})".encode()
        try:
            check_workbuddy_resources(broken)
        except ValueError as error:
            assert missing in str(error)
        else:
            raise AssertionError(f"Missing resource accepted: {missing}")
    assert b"scripts/initialize.ps1 -Action agent-setup -PlanOnly" in members["SKILL.md"]
    setup = [*args[:args.index("-File")+1], skill / "scripts/initialize.ps1",
             "-Action", "agent-setup", "-PlanOnly"]
    asset = skill / "assets/init.tar.xz"
    packed = asset.read_bytes()
    outer = json.loads((skill / "release.json").read_bytes())
    assert outer["sha256"] == hashlib.sha256(packed).hexdigest()
    with tarfile.open(fileobj=BytesIO(packed), mode="r:xz") as archive:
        assert archive.getnames() == ["init.zip"]
        original = archive.extractfile("init.zip").read()
        assert hashlib.sha256(original).hexdigest() == pin["sha256"]
    with ZipFile(BytesIO(original)) as init:
        runtime = "playablerelay-init/assets/runtime/"
        naming = "skills/unreal-asset-naming/"
        assert (".agents/" + naming + "SKILL.md").encode() in init.read(runtime + "seed/AGENTS.md")
        for name in ("git-service.ps1", "git-transfer.ps1"):
            module = f"skills/unreal-project-sync/scripts/{name}"
            assert init.read(runtime + module) == (ROOT / "clients/playablerelay-start/scripts" / name).read_bytes()
            assert f"scripts/{name}" not in members
            assert f"Join-Path $runtime '{module}'".encode() in members["scripts/start-project.ps1"]
        for member in ("SKILL.md", "scripts/check_asset_name.py"):
            assert init.read(runtime + naming + member) == (ROOT / naming / member).read_bytes()
        audio = "skills/unreal-audio-generation/"
        assert (".agents/" + audio + "SKILL.md").encode() in init.read(runtime + "seed/AGENTS.md")
        for member in ("SKILL.md", ".gitignore", "scripts/audio.py", "scripts/providers.py", "scripts/pcm.py"):
            assert init.read(runtime + audio + member) == (ROOT / audio / member).read_bytes()
        assert not any("config.local.json" in path or path.endswith(".dpapi")
                       for path in init.namelist() if path.startswith(runtime + audio))
        for tool in ("prepare", "pipeline", "generate", "blender_mcp"):
            path = f"skills/unreal-model-generation/scripts/{tool}.py"
            assert init.read(runtime + path) == (ROOT / path).read_bytes()
        assert b"project.assetcustoms_import" in init.read(runtime + "skills/unreal-model-generation/SKILL.md")
        assert b"project.assetcustoms_export" in init.read(runtime + "skills/unreal-asset-reimport/SKILL.md")
    manifest = skill / "init-release.json"
    manifest.write_text(json.dumps(dict(pin, uri="offline-test://unavailable")), encoding="utf-8")
    setup_plan = run(setup, env=environment, cwd=work)
    assert all(marker in setup_plan for marker in ("UV_PLAN", "PYTHON_PLAN", "PLAN_ONLY")), setup_plan
    assert json.loads(run(args, env=environment, cwd=work))["status"] == "planned"
    asset.write_bytes(packed + b"unexpected")
    assert json.loads(run(setup, env=environment, cwd=work, success=False))["code"] == "HASH_MISMATCH"
    failed = json.loads(run(args, env=environment, cwd=work, success=False))
    assert failed["code"] == "HASH_MISMATCH", failed
    asset.write_bytes(packed)
    wrong_pin = dict(pin, sha256="0" * 64)
    manifest.write_text(json.dumps(wrong_pin), encoding="utf-8")
    assert json.loads(run(setup, env=environment, cwd=work, success=False))["code"] == "HASH_MISMATCH"
    failed = json.loads(run(args, env=environment, cwd=work, success=False))
    assert failed["code"] == "HASH_MISMATCH", failed
    # Exercise the original launcher in a disposable copy without an XZ reader.
    manifest.write_text(json.dumps(pin), encoding="utf-8")
    reader = skill / "scripts/acquire.ps1"
    script = reader.read_bytes()
    assert script.count(b"System32/tar.exe") == 1
    reader.write_bytes(script.replace(b"System32/tar.exe", b"System32/missing-reader.exe"))
    offline = dict(environment, PLAYABLERELAY_OFFLINE="1")
    decoder = skill / "scripts/RelayInitReader.cs"
    assert decoder.read_bytes() == (ROOT / "clients/playablerelay-start/scripts/RelayInitReader.cs").read_bytes()
    assert json.loads(run(args, env=offline, cwd=work))["status"] == "planned"
    assert "PLAN_ONLY" in run([*setup, "-Offline"], env=offline, cwd=work)
    xz = Path(offline["LOCALAPPDATA"]) / "PlayableRelay/runtimes/xz-5.8.5/xz.exe"
    installer = [*args[:args.index("-File")+1], skill / "scripts/install-xz.ps1", "-InstallerDirectory", work]
    assert "XZ_PLAN" in run([*installer, "-PlanOnly"], env=offline, cwd=work)
    assert not xz.exists()
    run([*installer, "-Offline"], env=offline, cwd=work, success=False)
    (work / "xz-5.8.5-windows.zip").write_bytes(b"wrong archive")
    run([*installer, "-Offline"], env=offline, cwd=work, success=False)
    assert not xz.exists()
    xz.parent.mkdir(parents=True, exist_ok=True)
    xz.write_bytes(b"unrecognized executable")
    run(installer, env=offline, cwd=work, success=False)
    assert xz.read_bytes() == b"unrecognized executable"
    xz.unlink()
    manifest.write_text(json.dumps(wrong_pin), encoding="utf-8")
    assert json.loads(run(args, env=offline, cwd=work, success=False))["code"] == "HASH_MISMATCH"
    manifest.write_text(json.dumps(pin), encoding="utf-8")
    # With a valid outer digest but truncated data the decoder must stop before extraction.
    asset.write_bytes(packed[:64])
    metadata = skill / "release.json"
    metadata.write_text(json.dumps(dict(outer, sha256=hashlib.sha256(packed[:64]).hexdigest())), encoding="utf-8")
    assert json.loads(run(args, env=offline, cwd=work, success=False))["code"] == "ARCHIVE_READER_UNAVAILABLE"
    asset.write_bytes(packed)
    metadata.write_text(json.dumps(outer), encoding="utf-8")
    # Exercise recovery even when policy prevents using the bundled decoder.
    decoder.unlink()
    assert json.loads(run(args, env=offline, cwd=work, success=False))["code"] == "ARCHIVE_READER_UNAVAILABLE"
    assert json.loads(run([*setup, "-Offline"], env=environment, cwd=work, success=False))["code"] == "ARCHIVE_READER_UNAVAILABLE"
    sibling = skill / pin["archive"]
    sibling.write_bytes(original)
    assert json.loads(run(args, env=offline, cwd=work))["status"] == "planned"
    sibling.unlink()
    # Before publication, substitute only the transport. Require the exact public
    # URI and let the real extractor verify both valid and tampered downloads.
    fetch = skill / "scripts/fetch-release.ps1"
    transport = fetch.read_bytes()
    fixture = work / "download.zip"
    fetch.write_text(
        'param($Uri,$Destination,$Sha256,[switch]$PrivateGitHubAsset)\n'
        'if ($Uri.AbsoluteUri -cne $env:TEST_URI -or $Sha256 -cne $env:TEST_SHA -or $PrivateGitHubAsset) { throw "Unexpected download" }\n'
        'Copy-Item -LiteralPath $env:TEST_ZIP -Destination $Destination -Force\n', encoding="ascii")
    online = dict(environment, TEST_ZIP=str(fixture), TEST_URI=pin["uri"], TEST_SHA=pin["sha256"],
                  PLAYABLERELAY_OFFLINE="0", LOCALAPPDATA=str(work / "fallback"))
    (work / "fallback/PlayableRelay/downloads").mkdir(parents=True)
    fixture.write_bytes(original + b"corrupt")
    assert json.loads(run(args, env=online, cwd=work, success=False))["code"] == "HASH_MISMATCH"
    fixture.write_bytes(original)
    assert json.loads(run(args, env=online, cwd=work))["status"] == "planned"
    fetch.write_bytes(transport)
    reader.write_bytes(script)
    asset.write_bytes(b"unsupported format")
    outer["sha256"] = hashlib.sha256(asset.read_bytes()).hexdigest()
    (skill / "release.json").write_text(json.dumps(outer), encoding="utf-8")
    failed = json.loads(run(args, env=environment, cwd=work, success=False))
    assert failed["code"] == "ARCHIVE_READER_UNAVAILABLE", failed
    local = Path(environment["LOCALAPPDATA"]) / "PlayableRelay/downloads" / pin["archive"]
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(original)
    assert json.loads(run(args, env=environment, cwd=work))["status"] == "planned"


def check_clients(archives, work, claude, codex, version=VERSION, wb_version=VERSION):
    pin = json.loads((SOURCE / "release.json").read_text())
    catalog = work / "catalog"
    for kind, prefix in (("workbuddy", SKILL), ("claude-skill", SKILL),
                         ("chatgpt-plugin", f"skills/{SKILL}"),
                         ("client-catalog", f"plugins/{PLUGIN}/skills/{SKILL}")):
        package_version = wb_version if kind == "workbuddy" else version
        with ZipFile(archives / f"playablerelay-{kind}-{package_version}.zip") as bundle:
            assert bundle.testzip() is None
            assert [n for n in bundle.namelist() if n.endswith("SKILL.md")] == [f"{prefix}/SKILL.md"]
            skill = bundle.read(f"{prefix}/SKILL.md").decode()
            assert "references/legacy-sync.md" in skill
            assert bundle.read(f"{prefix}/references/legacy-sync.md") == (
                ROOT / "clients/playablerelay-start/references/legacy-sync.md").read_bytes()
            assert skill.startswith("---\n") and f"name: {SKILL}\n" in skill
            if kind == "workbuddy":
                assert "engine_required" in skill and "-EngineRoot" in skill and "schema-only" in skill
                assert not re.search(r"\b(?:(?:Epic(?: Games)?|Fab) (?:account|credentials?)|(?:sign|log)[ -]?in)\b",
                                     skill, re.I), "WorkBuddy setup must not prompt for account access"
                bundle.extractall(work / "workbuddy")
                for key in ("name", "display_name", "display_name_en", "description", "description_zh",
                            "description_en", "version", "author"):
                    assert any(line.startswith(key + ": ") for line in skill.split("---\n")[1].splitlines()), key
            if kind == "workbuddy":
                assert json.loads(bundle.read(f"{prefix}/init-release.json")) == pin
                assert not any(name.endswith(".zip") for name in bundle.namelist())
            else:
                assert json.loads(bundle.read(f"{prefix}/release.json")) == pin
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
    wb_entry = work / "workbuddy" / SKILL / "scripts/start-project.ps1"
    wb_args = [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", wb_entry, "-Action", "plan-project", "-ProjectDirectory", project, "-SddSpace", "Design/SDD"]
    wb_plan = json.loads(run(wb_args, env=environment, cwd=work))
    assert wb_plan["status"] == "planned" and not project.exists()
    check_workbuddy_init(wb_args, work, environment, pin)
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
    results = ["four-zip-layouts", "market-fields", "workbuddy-windows-plan", "runtime-pin", "restricted-path",
               "windows-handoff", "invalid-requests", "repeat-plan", "tampered-archive"]
    results.extend(["workbuddy-size", "workbuddy-resource-references", "environment-only-plan",
                    "model-tools-in-init", "audio-tools-in-init", "bundled-init-digest", "plan-without-release-url",
                    "both-digests-enforced", "offline-bundled-xz-reader", "xz-install-guards", "local-zip-fallback"])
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
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--marketplace", action="store_true", help="Check candidate listings with PyYAML.")
    parser.add_argument("--init-archive", type=Path)
    parser.add_argument("--claude", help="Optional native Claude Code executable")
    parser.add_argument("--codex", help="Optional native Codex executable")
    parser.add_argument("--project", type=Path, help="Deployed project directory or .uproject file for native Codex discovery")
    args = parser.parse_args()
    archives = args.archives or ROOT / ("dist/marketplace" if args.marketplace else "dist/clients")
    version, wb_version = VERSION, LISTING["workbuddyVersion"]
    pin = json.loads((SOURCE / "release.json").read_text())
    with TemporaryDirectory(prefix="relay-clients-") as temp:
        work = Path(temp)
        for copy in build_clients(args.init_archive or ROOT / "dist/skills" / pin["archive"], work / "rebuild"):
            assert copy.read_bytes() == (archives / copy.name).read_bytes(), copy.name
        assert (work / "rebuild/SHA256SUMS").read_bytes() == (archives / "SHA256SUMS").read_bytes()
        workbuddy_pin = check_workbuddy_pin(archives, wb_version)
        passed = check_clients(archives, work, args.claude, args.codex, version, wb_version)
        passed.append(workbuddy_pin)
        if args.marketplace:
            check_marketplace(archives, version, wb_version)
            passed.append("marketplace-metadata")
        if args.project:
            if not args.codex:
                parser.error("--project requires --codex")
            project = args.project.resolve(strict=True)
            if project.is_file() and project.suffix.lower() == ".uproject":
                project = project.parent
            skills = sorted((project / ".agents/skills").glob("unreal-*/SKILL.md"))
            required = {"unreal-asset-naming", "unreal-project-sync", "unreal-model-generation", "unreal-asset-reimport",
                        "unreal-editor", "unreal-fab", "unreal-audio-generation"}
            missing = required - {path.parent.name for path in skills}
            assert not missing, f"Missing deployed project skills in {project}: {sorted(missing)}"
            profile = work / "project-codex"
            profile.mkdir()
            discover_codex_skill(args.codex, dict(os.environ, CODEX_HOME=str(profile)), project, skills)
            passed.append("codex-project-skills-discovery")
        print(json.dumps({"status": "passed", "checks": ["reproducible-build", *passed]}))
