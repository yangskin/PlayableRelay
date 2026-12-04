"""Check the public Windows entry point without changing an installed agent profile."""
import json
import os
from pathlib import Path
from hashlib import sha256
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
CATALOG = ROOT / "dist/clients/playablerelay-client-catalog-1.0.3.zip"


def check(work):
    guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
    url = re.search(r"\$uri = '(https://raw\.githubusercontent\.com/yangskin/PlayableRelay/[0-9a-f]{40}/install\.ps1)'", guide)[1]
    digest = re.search(r"\$expected = '([0-9a-f]{64})'", guide)[1]
    installer = work / "install.ps1"
    with urlopen(url, timeout=30) as download:
        installer.write_bytes(download.read())
    assert installer.read_bytes() == (ROOT / "install.ps1").read_bytes()
    assert sha256(installer.read_bytes()).hexdigest() == digest
    profile = work / "profile"
    project = profile / "Unreal Projects/MyFirstUE"
    env = dict(os.environ, USERPROFILE=str(profile), LOCALAPPDATA=str(work / "local"), PATH=str(SYSTEM))
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "PLAYABLERELAY_GITHUB_TOKEN"):
        env.pop(name, None)

    def run(mode, *args, expected=0):
        command = [SYSTEM / "WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-NonInteractive",
                   "-ExecutionPolicy", "Bypass", "-File", installer, "-Client", "Codex",
                   "-Mode", mode, *args]
        result = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=180)
        assert result.returncode == expected, (result.returncode, result.stdout, result.stderr)
        return json.loads(result.stdout)

    first = run("Install")
    skill = Path(first["skillPath"])
    expected_skill = profile / ".agents/skills/playablerelay-start/SKILL.md"
    assert skill.samefile(expected_skill), (skill, expected_skill)
    assert first["status"] == "installed" and skill.is_file()
    assert run("Install", "-Archive", CATALOG)["status"] == "reused"
    old_zip = work / "old-catalog.zip"
    with urlopen("https://github.com/yangskin/PlayableRelay/releases/download/v0.2.0.dev16/playablerelay-client-catalog-1.0.2.zip", timeout=60) as response:
        old_zip.write_bytes(response.read())
    assert sha256(old_zip.read_bytes()).hexdigest() == "d1ade5e69a1f4e9ff155253db514cdafc93de2cd31f1e8437bc68751bd24ba59"
    with ZipFile(old_zip) as bundle:
        bundle.extractall(work / "old")
    old_root = work / "old/plugins/playablerelay/skills"
    old_skill = old_root / "playablerelay-start/SKILL.md"
    original = old_skill.read_bytes()
    old_skill.write_bytes(original + b"previous edit")
    assert run("Install", "-SkillsRoot", old_root, "-Archive", CATALOG, expected=1)["code"] == "SKILL_CONFLICT"
    assert old_skill.read_bytes() == original + b"previous edit"
    old_skill.write_bytes(original)
    assert run("Install", "-SkillsRoot", old_root, "-Archive", CATALOG)["status"] == "upgraded"
    assert old_skill.read_bytes() == skill.read_bytes()
    planned = run("Plan", "-Archive", CATALOG)
    receipt = json.loads(Path(planned["receiptPath"]).read_text(encoding="utf-8-sig"))
    assert planned["status"] == receipt["status"] == "planned" and not project.exists()
    assert Path(planned["projectDirectory"]).resolve() == project.resolve()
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
    print("Public download, install, upgrade, reuse, restricted-PATH plan, digest rejection and edit preservation passed.")
