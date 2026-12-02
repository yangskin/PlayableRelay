"""Check revision selection (including LFS), player instructions and archive integrity."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from ue_package_playtest import checked_controls, check_project_debug_paths, git, snapshot, write_delivery


def save(repo, label):
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Relay", "-c", "user.email=relay@test.invalid",
        "-c", "commit.gpgSign=false", "commit", "-m", label)
    return git(repo, "rev-parse", "HEAD")


def verify(root):
    debug_binary = root / "DebugPath.exe"
    for filename in (b"Game.pdb", rb"C:\Users\fixture\Game.pdb"):
        debug_binary.write_bytes(b"RSDS" + bytes(20) + filename + b"\x00")
        try:
            check_project_debug_paths(debug_binary)
        except ValueError:
            assert filename != b"Game.pdb"
        else:
            assert filename == b"Game.pdb"
    for encoding in ("utf-8", "utf-16le"):
        source_name = (root / "Source/Drawbridge.cpp").as_posix().upper()
        debug_binary.write_bytes(bytes(4 * 1024 * 1024 - 5) + source_name.encode(encoding))
        try:
            check_project_debug_paths(debug_binary, (root,))
        except ValueError as exc:
            assert "local source directory" in str(exc)
        else:
            raise AssertionError("Accepted a local source filename embedded outside CodeView")
    repo = root / "游戏 files"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "lfs", "install", "--local")
    git(repo, "lfs", "track", "*.fbx")
    nested = repo / "Nested game"
    nested.mkdir()
    descriptor = nested / "Game.uproject"
    descriptor.write_text('{"EngineAssociation":"5.9"}')
    controls = nested / "Controls.md"
    model = nested / "Deck.fbx"
    revisions = []
    for number in (1, 2):
        instructions = f"按 E 触发，试玩版本 {number}"
        controls.write_text(instructions, encoding="utf-8")
        binary = bytes([0, 255, number]) * 2000
        model.write_bytes(binary)
        commit = save(repo, f"version {number}")
        revisions.append((commit, instructions, binary))
    controls.write_text("local unsaved preference", encoding="utf-8")
    status = git(repo, "status", "--porcelain")
    for index, (commit, instructions, binary) in enumerate(revisions):
        game, actual = snapshot(descriptor, commit[:12], root / f"isolated-{index}")
        assert actual == commit and (game.parent / model.name).read_bytes() == binary
        assert checked_controls(game, "Controls.md") == instructions
        folder = root / f"cooked-fixture-{index}"
        folder.mkdir()
        exe = folder / "Game.exe"
        exe.write_bytes(b"MZ" + binary)
        pak = folder / "Content/Paks/Game.pak"
        pak.parent.mkdir(parents=True)
        pak.write_bytes(binary)
        redistributable = folder / "Engine/Extras/Redist/en-us/vc_redist.x64.exe"
        redistributable.parent.mkdir(parents=True)
        redistributable.write_bytes(b"synthetic redistribution fixture")
        target = root / f"delivery-{index}.zip"
        write_delivery(folder, target, instructions, actual, "5.9.0-fixture", "Game")
        with ZipFile(target) as archive:
            manifest = json.loads(archive.read("playtest-manifest.json"))
            assert manifest["revision"] == commit and manifest["launcher"] == exe.name
            assert instructions in archive.read("PLAYTEST.md").decode()
            assert sha256(archive.read("PLAYTEST.md")).hexdigest() == manifest["controlsSha256"]
            assert set(manifest["files"]) == {"Content/Paks/Game.pak", "Game.exe",
                "Engine/Extras/Redist/en-us/vc_redist.x64.exe", "ue_playtest_prerequisites.ps1"}
            assert b"-Action ensure" in archive.read("PLAYTEST.md")
            for name, digest in manifest["files"].items():
                assert digest == sha256(archive.read(name)).hexdigest()
        for bad in ("../secrets.md", str(controls), "Game.uproject"):
            try:
                checked_controls(game, bad)
            except ValueError:
                pass
            else:
                raise AssertionError(f"Accepted invalid controls path: {bad}")
    try:
        snapshot(descriptor, "missing-version", root / "missing")
    except subprocess.CalledProcessError:
        assert not (root / "missing").exists()
    else:
        raise AssertionError("Accepted missing revision")
    assert git(repo, "status", "--porcelain") == status
    assert controls.read_text(encoding="utf-8") == "local unsaved preference"
    assert git(repo, "rev-parse", "HEAD") == revisions[-1][0]


if __name__ == "__main__":
    with TemporaryDirectory(prefix="Relay-Package-Test-") as directory:
        verify(Path(directory))
    print("PLAYTEST_DELIVERY_OK two Git revisions, LFS payloads, controls, hashes and working copy")
