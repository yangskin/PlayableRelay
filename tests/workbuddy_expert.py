"""Verify the bundled expert and its extracted Windows plan entry."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from package_client_skills import LISTING, workbuddy_prompt_resources, write_archive
from package_workbuddy_expert import CONFIG, INIT, OUTPUT, SOURCE, build

AVATAR_SHA = "ee021ec20f978e4b236d47d3388dd7ad53c9ca416ad8632e8261954b730bdc28"
INTRO = "没有开发经验，也能用虚幻引擎创作。帮你搭好开发环境、整理一页策划案，编译并在编辑器里试玩。"


def check_prompt_references(bundle, base, member):
    """Resources installed later in a game are unavailable to the expert importer."""
    text = bundle.read(member).decode()
    parent = member.rpartition("/")[0] + "/"
    names = set(bundle.namelist())
    for ref in workbuddy_prompt_resources(text):
        assert base + ref in names or parent + ref in names, f"{member} references missing file {ref}"


def verify(path, work):
    base = "playablerelay-expert/"
    with ZipFile(path) as z:
        names = z.namelist()
        assert not z.testzip() and len(set(names)) == len(names)
        assert all(n.startswith(base) and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names)
        config = json.loads(z.read(base + CONFIG))
        assert path.name == f"playablerelay-workbuddy-expert-{config['version']}.zip"
        assert config["plugin"] == config["name"] == base[:-1]
        assert config["displayName"]["zh"] == "虚幻游戏开发专家"
        assert config["expertType"] == "agent" and config["categoryId"] == "03-GameSpatial"
        # Memory and UEEditor are project-local. The expert needs no connection at launch.
        assert config["dependencies"] == {"connectors": []}
        assert base + ".mcp.json" not in names
        assert config["displayDescription"]["zh"] == INTRO and 40 <= len(INTRO) <= 50
        assert len(config["tags"]) == len(config["quickPrompts"]) == 3
        assert config["defaultInitPrompt"] == config["quickPrompts"][0]
        for item in [config["displayName"], config["profession"], config["displayDescription"],
                     *config["tags"], *config["quickPrompts"]]:
            assert item["en"].strip() and item["zh"].strip()
        assert config["agents"] == [f"./agents/{config['agentName']}.md"]
        entry = base + config["agents"][0][2:]
        check_prompt_references(z, base, entry)
        agent = z.read(entry).decode()
        first, header, body = agent.split("---\n", 2)
        meta = yaml.safe_load(header)
        assert not first and meta["name"] == config["agentName"]
        assert "tools" not in meta and meta["maxTurns"] == 100
        assert all(meta[k] == config[k] for k in ("displayName", "profession"))
        review = (SOURCE.parent / "workbuddy-expert-review.md").read_text(encoding="utf-8")
        assert review[review.index("### Role and scope"):review.index("## P111 ")].strip() in body
        for rule in ("task-begin", "task-resume", "task-finish", "verified=true", "creator_reason_verified=true",
                     "task-memory", "task_context", "latest_memories", "context_token", "task_id",
                     "project_shared", "read it back", "agent instructions in that project root",
                     "gameplay and the design brief", "asset naming and management", "reminders only",
                     "Apply mid-task changes without reconfirmation", "Respect explicit wait or stop requests",
                     "Designer", "FieldNotify", "project.native_schema", "Skip packaging by default"):
            assert rule in body, f"Missing expert rule in {path.name}: {rule}"
        assert len(body.split()) <= 800
        readme = z.read(base + "README.md").decode()
        assert readme.startswith("# 虚幻游戏开发专家\n") and INTRO in readme
        version = LISTING["workbuddyVersion"]
        assert "虚幻游戏开发" in body
        assert all(p["zh"] in review for p in config["quickPrompts"])
        png = z.read(base + config["avatar"])
        assert sha256(png).hexdigest() == AVATAR_SHA
        assert len(png) <= 500000 and png[16:24] == (512).to_bytes(4, "big") * 2
        assert "skills/playablerelay-start/SKILL.md" in body and "incomplete expert package" in body
        for text in (body, readme):
            assert "playablerelay-workbuddy-" not in text and "上传技能" not in text
            assert LISTING["workbuddySha256"] not in text
        assert meta["skills"] == ["playablerelay-start"] and config["skills"] == ["./skills/playablerelay-start"]
        skill_root = base + "skills/playablerelay-start/"
        check_prompt_references(z, base, skill_root + "SKILL.md")
        skill = z.read(skill_root + "SKILL.md").decode()
        assert "engine_required" in skill and "-EngineRoot" in skill
        fields = yaml.safe_load(skill.split("---\n", 2)[1])
        assert fields["display_name"] == "虚幻游戏开发" and fields["name"] == meta["skills"][0]
        assert fields["version"] == version
        pin = json.loads(z.read(skill_root + "init-release.json"))
        assert pin == json.loads((SOURCE.parent / "playablerelay-start/release.json").read_text(encoding="utf-8"))
        with tarfile.open(fileobj=BytesIO(z.read(skill_root + "assets/init.tar.xz")), mode="r:xz") as tar:
            init = tar.extractfile("init.zip").read()
        assert sha256(init).hexdigest() == pin["sha256"]
        with ZipFile(BytesIO(init)) as runtime:
            root = "playablerelay-init/assets/runtime/"
            guide = runtime.read(root + "seed/AGENTS.md")
            assert b"AGENTS.md" in runtime.read(root + "seed/CODEBUDDY.md")
            assert b"Design/GameBrief.md" in guide and root + "seed/Design/GameBrief.md" in runtime.namelist()
            assert b"Never wait for design approval" in guide
            assert b"continue-request" in runtime.read(root + "tools/project_brief.py")
            assert b"reminders only" in runtime.read(root + "skills/unreal-sdd/SKILL.md")
            assert b"Skip legacy approval commands" in runtime.read(root + "skills/unreal-gameplay/references/first-game.md")
            for name in ("unreal-ui-assembly", "unreal-blueprint", "unreal-cpp", "unreal-gameplay",
                         "unreal-asset-naming", "unreal-project-sync", "unreal-audio-generation"):
                assert root + f"skills/{name}/SKILL.md" in runtime.namelist()
                assert f".agents/skills/{name}/SKILL.md".encode() in guide
            for reference in ("round-switch", "network-and-abilities"):
                assert root + f"skills/unreal-gameplay/references/{reference}.md" in runtime.namelist()
            assert [name for name in runtime.namelist() if name.startswith(root + "seed/Content/")] == [
                root + "seed/Content/Maps/L_Empty.umap"]
        # Compare the entire embedded skill to the standalone release without fetching it.
        members = {n.removeprefix(base + "skills/"): z.read(n) for n in names if n.startswith(skill_root)}
        assert len(names) == len(members) + 4
        standalone = write_archive(work, "workbuddy", version, members)
        assert sha256(standalone.read_bytes()).hexdigest() == LISTING["workbuddySha256"]
        z.extractall(work)
    entry = work / base / "skills/playablerelay-start/scripts/start-project.ps1"
    system = Path(os.environ["SystemRoot"]) / "System32"
    project = work / "Empty Project"
    cmd = [system / "WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-NonInteractive",
           "-ExecutionPolicy", "Bypass", "-File", entry, "-Action", "plan-project",
           "-ProjectDirectory", project, "-SddSpace", "Design/SDD"]
    env = dict(os.environ, LOCALAPPDATA=str(work / "local"), PATH=str(system), PLAYABLERELAY_OFFLINE="1")
    result = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=160)
    assert result.returncode == 0, (result.stdout[-1200:], result.stderr[-500:])
    assert json.loads(result.stdout.decode("utf-8-sig"))["status"] == "planned" and not project.exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path, default=INIT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="expert-check-") as temp:
        work = Path(temp)
        copy, = build(work / "rebuild", args.init_archive)
        assert list(copy.parent.glob("*.zip")) == [copy]
        final = args.output_dir / copy.name
        assert copy.read_bytes() == final.read_bytes()
        digest = sha256(final.read_bytes()).hexdigest()
        for directory in (copy.parent, args.output_dir):
            assert (directory / "SHA256SUMS").read_bytes() == f"{digest}  {final.name}\n".encode("ascii")
        verify(final, work)
        print("verified", final.name, digest)
