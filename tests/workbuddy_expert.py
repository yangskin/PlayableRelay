"""Verify the final expert archives, including the extracted Windows plan entry."""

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
from package_workbuddy_expert import CLIENT, CLIENT_SHA, CONFIG, OUTPUT, SOURCE, build

AVATAR_SHA = "ee021ec20f978e4b236d47d3388dd7ad53c9ca416ad8632e8261954b730bdc28"
INTRO = "没有开发经验，也能用虚幻引擎创作，并授权专家安装所需技能。"


def verify(path, work):
    lite = path.stem.endswith("-lite")
    base = "playablerelay-expert/"
    with ZipFile(path) as z:
        names = z.namelist()
        assert not z.testzip() and len(set(names)) == len(names)
        assert all(n.startswith(base) and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names)
        config = json.loads(z.read(base + CONFIG))
        assert config["plugin"] == config["name"] == base[:-1]
        assert config["displayName"]["zh"] == "虚幻游戏开发专家"
        assert config["expertType"] == "agent" and config["categoryId"] == "03-GameSpatial"
        assert config["displayDescription"]["zh"] == INTRO
        assert len(config["tags"]) == len(config["quickPrompts"]) == 3
        assert config["defaultInitPrompt"] == config["quickPrompts"][0]
        for item in [config["displayName"], config["profession"], config["displayDescription"],
                     *config["tags"], *config["quickPrompts"]]:
            assert item["en"].strip() and item["zh"].strip()
        assert config["agents"] == [f"./agents/{config['agentName']}.md"]
        agent = z.read(base + config["agents"][0][2:]).decode()
        first, header, body = agent.split("---\n", 2)
        meta = yaml.safe_load(header)
        assert not first and meta["name"] == config["agentName"]
        assert "tools" not in meta and meta["maxTurns"] == 100
        assert all(meta[k] == config[k] for k in ("displayName", "profession"))
        review = (SOURCE.parent / "workbuddy-expert-review.md").read_text(encoding="utf-8")
        assert review[review.index("### Role and scope"):review.index("## P111 ")].strip() in body
        memory = body.split("### Recover decisions and protect creative control", 1)[1].split("### Engineering decisions", 1)[0]
        for step in ("task-begin", "task-resume", "task-finish", "verified=true", ".playablerelay/runtime/relay.cmd task-memory", "Before the first edit", "operation: task_context",
                     '"operation":"latest_memories"', "omit the new `task_id` from cross-task recall",
                     "After any completed development change", "operation: record", "operation: get",
                     "even when no Git commit or explicit handoff is requested"):
            assert step in memory, f"Missing expert Memory step in {path.name}: {step}"
        engineering = body.split("### Engineering decisions\n", 1)[1].split("### Execute and verify", 1)[0]
        for rule in ("Investigate statically first", "one authoritative owner and one write path",
                     "Use C++ for algorithms", "Use Blueprints only where", "restore any temporary test value",
                     "Name variables by meaning and units", "brief comments", "Remove superseded paths",
                     "smallest sufficient checks", "Preserve mandatory project checks"):
            assert rule in engineering, f"Missing expert rule in {path.name}: {rule}"
        readme = z.read(base + "README.md").decode()
        assert readme.startswith("# 虚幻游戏开发专家\n") and INTRO in readme
        assert CLIENT_SHA in body and CLIENT.name in body and CLIENT.name in readme
        assert "虚幻游戏开发" in body
        assert all(p["zh"] in review for p in config["quickPrompts"])
        png = z.read(base + config["avatar"])
        assert sha256(png).hexdigest() == AVATAR_SHA
        assert len(png) <= 500000 and png[16:24] == (512).to_bytes(4, "big") * 2
        if lite:
            assert "skills" not in config and "skills" not in meta and len(names) == 4
            return
        assert meta["skills"] == ["playablerelay-start"] and config["skills"] == ["./skills/playablerelay-start"]
        skill = z.read(base + "skills/playablerelay-start/SKILL.md").decode()
        fields = yaml.safe_load(skill.split("---\n", 2)[1])
        assert fields["display_name"] == "虚幻游戏开发" and fields["name"] == meta["skills"][0]
        assert CLIENT.name == f"playablerelay-workbuddy-{fields['version']}.zip"
        skill_root = base + "skills/playablerelay-start/"
        pin = json.loads(z.read(skill_root + "init-release.json"))
        assert pin == json.loads((SOURCE.parent / "playablerelay-start/release.json").read_text(encoding="utf-8"))
        with tarfile.open(fileobj=BytesIO(z.read(skill_root + "assets/init.tar.xz")), mode="r:xz") as tar:
            init = tar.extractfile("init.zip").read()
        assert sha256(init).hexdigest() == pin["sha256"]
        with ZipFile(BytesIO(init)) as runtime:
            root = "playablerelay-init/assets/runtime/"
            assert root + "skills/unreal-asset-naming/SKILL.md" in runtime.namelist()
            assert b"unreal-asset-naming" in runtime.read(root + "seed/AGENTS.md")
            for name in ("unreal-ui-assembly", "unreal-blueprint", "unreal-cpp", "unreal-gameplay"):
                assert root + f"skills/{name}/SKILL.md" in runtime.namelist()
                assert f".agents/skills/{name}/SKILL.md".encode() in runtime.read(root + "seed/AGENTS.md")
            for reference in ("round-switch", "network-and-abilities"):
                assert root + f"skills/unreal-gameplay/references/{reference}.md" in runtime.namelist()
            assert [name for name in runtime.namelist() if name.startswith(root + "seed/Content/")] == [
                root + "seed/Content/Maps/L_Empty.umap"]
        with ZipFile(CLIENT) as client:
            assert len(names) == len(client.namelist()) + 4
            for name in client.namelist():
                assert z.read(base + "skills/" + name) == client.read(name)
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
    with TemporaryDirectory(prefix="expert-check-") as temp:
        work = Path(temp)
        for copy in build(work / "rebuild"):
            final = OUTPUT / copy.name
            assert copy.read_bytes() == final.read_bytes()
            verify(final, work)
            print("verified", final.name, sha256(final.read_bytes()).hexdigest())
        assert (work / "rebuild/SHA256SUMS").read_bytes() == (OUTPUT / "SHA256SUMS").read_bytes()
    print(f"Listing warning: approved description has {len(INTRO)} characters. WorkBuddy specifies 40-50.")
