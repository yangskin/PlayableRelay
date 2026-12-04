"""Check the public Windows entry point without changing an installed agent profile."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
CATALOG = ROOT / "dist/clients/playablerelay-client-catalog-1.0.2.zip"


def check(work):
    project = work / "My First UE"
    profile = work / "profile"
    env = dict(os.environ, USERPROFILE=str(profile), LOCALAPPDATA=str(work / "local"), PATH=str(SYSTEM))
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "PLAYABLERELAY_GITHUB_TOKEN"):
        env.pop(name, None)

    def run(mode, *args, expected=0):
        command = [SYSTEM / "WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-NonInteractive",
                   "-ExecutionPolicy", "Bypass", "-File", ROOT / "install.ps1", "-Client", "Codex",
                   "-ProjectDirectory", project, "-Mode", mode, *args]
        result = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=180)
        assert result.returncode == expected, (result.returncode, result.stdout, result.stderr)
        return json.loads(result.stdout)

    first = run("Install")
    skill = Path(first["skillPath"])
    assert skill == profile / ".agents/skills/playablerelay-start/SKILL.md"
    assert first["status"] == "installed" and skill.is_file()
    assert run("Install", "-Archive", CATALOG)["status"] == "reused"
    planned = run("Plan", "-Archive", CATALOG)
    receipt = json.loads(Path(planned["receiptPath"]).read_text(encoding="utf-8-sig"))
    assert planned["status"] == receipt["status"] == "planned" and not project.exists()
    assert planned["nextAction"] == "provision-project"
    damaged = work / "damaged.zip"
    damaged.write_bytes(CATALOG.read_bytes() + b"modified")
    assert run("Install", "-Archive", damaged, expected=1)["code"] == "HASH_MISMATCH"
    skill.write_text("previous local edits", encoding="utf-8")
    assert run("Deploy", "-Archive", CATALOG, expected=1)["code"] == "SKILL_CONFLICT"
    assert skill.read_text(encoding="utf-8") == "previous local edits" and not project.exists()
    assert not list(skill.parent.parent.glob(".relay-install-*"))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="relay-public-") as temp:
        check(Path(temp))
    print("Public download, install, reuse, restricted-PATH plan, digest rejection and edit preservation passed.")
