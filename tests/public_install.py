"""Check the public Windows entry point without changing an installed agent profile."""
import argparse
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


def check(work, candidate):
    guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
    url = re.search(r"\$uri = '(https://raw\.githubusercontent\.com/yangskin/PlayableRelay/[0-9a-f]{40}/install\.ps1)'", guide)[1]
    digest = re.search(r"\$expected = '([0-9a-f]{64})'", guide)[1]
    installer = work / "install.ps1"
    if candidate:
        installer.write_bytes((ROOT / "install.ps1").read_bytes())
    else:
        with urlopen(url, timeout=30) as download:
            installer.write_bytes(download.read())
    assert installer.read_bytes() == (ROOT / "install.ps1").read_bytes()
    assert sha256(installer.read_bytes()).hexdigest() == digest, "Pin the candidate installer bytes in INSTALL.md before release."
    script = installer.read_text(encoding="utf-8")
    catalog_url = re.search(r"\$url = '(https://github\.com/yangskin/PlayableRelay/releases/download/[^']+)'", script)[1]
    catalog_digest = re.search(r"\$digest = '([0-9a-f]{64})'", script)[1]
    catalog = ROOT / "dist/clients" / catalog_url.rsplit("/", 1)[-1]
    if not catalog.is_file():
        catalog = work / catalog.name
        with urlopen(catalog_url, timeout=60) as response:
            catalog.write_bytes(response.read())
    assert sha256(catalog.read_bytes()).hexdigest() == catalog_digest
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

    first = run("Install", "-Archive", catalog) if candidate else run("Install")
    skill = Path(first["skillPath"])
    expected_skill = profile / ".agents/skills/playablerelay-start/SKILL.md"
    assert skill.samefile(expected_skill), (skill, expected_skill)
    assert first["status"] == "installed" and skill.is_file()
    # The public installer stays on its published catalog during marketplace review.
    with ZipFile(catalog) as bundle:
        published = json.loads(bundle.read("plugins/playablerelay/plugin.json"))["version"]
    assert first["version"] == published
    assert catalog.name == f"playablerelay-client-catalog-{published}.zip" and catalog.name in guide
    assert run("Install", "-Archive", catalog)["status"] == "reused"
    for version, tag, prior_digest in (
        ("1.0.41", "clients-v1.0.41", "60ae75e11b6b46a7b7a6daf82348c31b4c519339ee2ec8a8b99d1441a947a50d"),
        ("1.0.40", "clients-v1.0.40", "c2c5c3d9d9c07056db6ed073f8a553cd6a27db2886399a2b4e1c95daa44935ee"),
        ("1.0.39", "clients-v1.0.39", "7074db7bf67e054908271518d73d6ac3860253739c616bc1c0d70cbdae5228e6"),
        ("1.0.38", "clients-v1.0.38", "7c050b270984921b2d66f8e6ce7ffb7ae80b6ac4494b413eff26a8fee8331423"),
        ("1.0.37", "clients-v1.0.37", "ef726a51b677a3b89ed1e73a40f5a83bd1dc33a1977c6cd9497890b99e073d5c"),
        ("1.0.36", "clients-v1.0.36", "7899695e28a3d307b6b6816bbfaf2da9e5de24159b468af2d7213504e1ba9bda"),
        ("1.0.35", "clients-v1.0.35", "a225f1e89ee6a42241d446254507e399d97da87ebfd00b4cf9ca67b4f48dcf35"),
        ("1.0.30", "clients-v1.0.30", "25d51b06e46773b6f8f4b994c5b00c7c9bfcae4cbf6cbff4778cb88e3704af40"),
        ("1.0.29", "clients-v1.0.29", "80df9d1621b83e75132603aaa51e60d9985dd8ec5389b8483d29f9cb2a0b8d24"),
        ("1.0.28", "clients-v1.0.28", "7833d7d1ef776914ae328be7a8bf0a55cf54523cf014d40e829df553fd8ffaf3"),
        ("1.0.27", "clients-v1.0.27", "bb6faec1fda0e6b79ebc1e54a7f9ba54df37ad5c63dd48b6e6a540fa425e6154"),
        ("1.0.21", "clients-v1.0.21", "234ffd0aed3effb0cf59886e938083fec10623a5b682fa82c879d37cf935bda6"),
        ("1.0.20", "clients-v1.0.20", "a956f2ee07e528d2e3e78381d1edb14e8714f3dc2105c51ade9848b5791192af"),
        ("1.0.19", "clients-v1.0.19", "e1d71b978dbce58ece4658067a42ad4bcaeadb2e1fcb59801fff4bad1996f658"),
        ("1.0.18", "clients-v1.0.18", "3bd05a9efc7cc890f7c4d25b38ae6f8c792e21cd0e35bfbd358004d95351ea71"),
        ("1.0.17", "clients-v1.0.17", "7d8a697b56ec17de63ec5212ed7b3fd40ce25c6d81f561a5702dd8558dc4e96f"),
        ("1.0.16", "clients-v1.0.16", "72c5b9a1c1202758ba00d84d7812c778ed4e0a737f19295cf803a437cfefc53c"),
        ("1.0.15", "clients-v1.0.15", "31d6843d227dc655d8a5acec155816a84cb9dc9134555c9c8153118f5888883f"),
        ("1.0.14", "clients-v1.0.14", "6a5dd6ae0b843ac0df69bc88d0fc1fd6947920e4ea6c32289640ac3a0074bac7"),
        ("1.0.13", "clients-v1.0.13", "917969352a53b4944147b9112b0d82084aaa201cfba199e5b2f6e18a9d9ea700"),
        ("1.0.12", "clients-v1.0.12", "03ea25ebb4b91d74622d3652fea4fa2ce94c5b60e9230e575f94ef79e83506ec"),
        ("1.0.2", "v0.2.0.dev16", "d1ade5e69a1f4e9ff155253db514cdafc93de2cd31f1e8437bc68751bd24ba59"),
        ("1.0.3", "clients-v1.0.3", "be6b26fddbcbb6a038dcd40ed7bdc52a2c861cc62220e13ea810d1ff7b891d9f"),
        ("1.0.4", "clients-v1.0.4", "c64b05dc2faf96bab4732f6565f28ef764dc7fefe7d6b35a828e66de42567124"),
        ("1.0.9", "clients-v1.0.9", "17f5c364a749f206976d85317ea6b83dabaa88e5fd1a36490a39bfcf6481750f"),
        ("1.0.5", "clients-v1.0.5", "a8f6b7a8af42db9304389fb2a2568ed61903e4d4d8e660266d984a55522c53df"),
    ):
        old_zip = work / f"old-{version}.zip"
        with urlopen(f"https://github.com/yangskin/PlayableRelay/releases/download/{tag}/playablerelay-client-catalog-{version}.zip", timeout=60) as response:
            old_zip.write_bytes(response.read())
        assert sha256(old_zip.read_bytes()).hexdigest() == prior_digest
        with ZipFile(old_zip) as bundle:
            bundle.extractall(work / version)
        old_root = work / version / "plugins/playablerelay/skills"
        old_skill = old_root / "playablerelay-start/SKILL.md"
        original = old_skill.read_bytes()
        old_skill.write_bytes(original + b"previous edit")
        assert run("Install", "-SkillsRoot", old_root, "-Archive", catalog, expected=1)["code"] == "SKILL_CONFLICT"
        assert old_skill.read_bytes() == original + b"previous edit"
        old_skill.write_bytes(original)
        assert run("Install", "-SkillsRoot", old_root, "-Archive", catalog)["status"] == "upgraded"
        assert old_skill.read_bytes() == skill.read_bytes()
    planned = run("Plan", "-Archive", catalog)
    receipt = json.loads(Path(planned["receiptPath"]).read_text(encoding="utf-8-sig"))
    assert planned["status"] == receipt["status"] == "planned" and not project.exists()
    assert Path(planned["projectDirectory"]).resolve() == project.resolve()
    assert planned["nextAction"] == "provision-project"
    damaged = work / "damaged.zip"
    damaged.write_bytes(catalog.read_bytes() + b"modified")
    assert run("Install", "-Archive", damaged, expected=1)["code"] == "HASH_MISMATCH"
    skill.write_text("previous local edits", encoding="utf-8")
    assert run("Deploy", "-Archive", catalog, expected=1)["code"] == "SKILL_CONFLICT"
    assert skill.read_text(encoding="utf-8") == "previous local edits" and not project.exists()
    assert not list(skill.parent.parent.glob(".relay-install-*"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", action="store_true", help="Use the installer from this checkout and its pinned catalog.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="relay-public-") as temp:
        check(Path(temp), args.candidate)
    print(("Local installer" if args.candidate else "Public installer") +
          ", install, upgrade, reuse, restricted-PATH plan, digest rejection and edit preservation passed.")
