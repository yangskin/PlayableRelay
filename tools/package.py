"""Build a reproducible, offline Windows distribution from the checked-out seed."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
import tomllib
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]

# The installed project and the onboarding client ship the same transfer implementation.
PROJECT_SYNC_MODULES = {
    f"skills/unreal-project-sync/scripts/{name}": f"clients/playablerelay-start/scripts/{name}"
    for name in ("git-service.ps1", "git-transfer.ps1")
}


def release_files(root):
    seed = (root / "seed-files.txt").read_text(encoding="utf-8-sig").splitlines()
    files = {
        "README.md", "relay.cmd", "seed-files.txt", "seed/AGENTS.md", "offline/managed.gitattributes", "offline/skills.gitattributes",
        "tools/verify_map.py", "tools/project_brief.py", "skills/playablerelay-deploy/SKILL.md",
        *(f"seed/{name}" for name in seed),
        "skills/unreal-audio-generation/.gitignore",
        *PROJECT_SYNC_MODULES,
    }
    for example in ("snake-3d", "drawbridge"):
        directory = f"examples/{example}"
        entries = (root / directory / "files.txt").read_text(encoding="utf-8").splitlines()
        files.update(f"{directory}/{name}" for name in [*entries, "files.txt", "tasks.md"])
    for name in files:
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name or path.as_posix() != name:
            raise ValueError(f"Unexpected project file path: {name}")
    for pattern in ("scripts/*.ps1", "docs/*.md", "offline/*.py", "offline/*.json",
                    "offline/*.ps1", "tools/ue_*.py", "tools/ue_*.ps1", "tools/ue_live_asset.inl", "tools/ue_game_entry.inl", "tools/ue_pie_observe.inl", "tools/ue_pie_generation.inl", "tools/*mcp*.py",
                    "tools/task_memory*.py", "tools/run_sop.py", "tools/sop_definition.py", "workflows/*.lisp",
                    "skills/unreal-*/SKILL.md", "skills/unreal-*/.gitattributes",
                    "skills/unreal-*/references/*.md", "skills/unreal-*/scripts/*.py", "skills/unreal-*/scripts/*.ps1"):
        files.update(p.relative_to(root).as_posix() for p in root.glob(pattern))
    # The visual SOP links to these two self-contained examples in the offline distribution.
    for case in ("agent-capture", "asset-visual-mcp"):
        evidence = root / "docs" / "validation" / case
        files.update(path.relative_to(root).as_posix() for path in evidence.iterdir()
                     if path.is_file() and path.suffix in {".md", ".json", ".png", ".mp4"})
    # This maintainer report cites the final ZIP digest.
    files.discard("docs/phase-one.md")
    files.discard("offline/toolchain-ue5.8-win64.v1.json")
    return sorted(files)


def checked_data(root, name):
    # The offline guide ships with the runtime. Public onboarding can change independently.
    source = "skills/playablerelay-init/runtime-README.md" if name == "README.md" else PROJECT_SYNC_MODULES.get(name, name)
    data = (root / source).read_bytes()
    if data.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
        raise ValueError(f"Missing Git LFS content in {name}. Run git lfs pull.")
    if name.endswith((".umap", ".uasset")) and data[:4] != bytes.fromhex("c1 83 2a 9e"):
        raise ValueError(f"Missing UE package data in {name}. Run git lfs pull.")
    return data


def add_member(bundle, name, data, *, compression=ZIP_STORED):
    # Fixed timestamps and permissions keep the archive independent of checkout time.
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    # Store pinned runtime entries by default to avoid zlib version differences.
    bundle.writestr(info, data, compress_type=compression)


def build(root, destination):
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / f"PlayableRelay-{version}.zip"
    with NamedTemporaryFile(dir=destination, suffix=".partial", delete=False) as temp:
        partial = Path(temp.name)
    try:
        manifest = {"schema": 1, "version": version, "platform": "win-amd64", "files": {}}
        with ZipFile(partial, "w") as bundle:
            for name in release_files(root):
                data = checked_data(root, name)
                manifest["files"][name] = sha256(data).hexdigest()
                add_member(bundle, name, data)
            add_member(bundle, "release-manifest.json",
                       (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
        digest = sha256(partial.read_bytes()).hexdigest()
        partial.replace(archive)
        archive.with_suffix(".zip.sha256").write_text(
            f"{digest}  {archive.name}\n", encoding="ascii"
        )
    finally:
        partial.unlink(missing_ok=True)
    return archive


def build_init_skill(root, release):
    """Include the checked release inside a skill installable without a checkout."""
    skill = root / "skills" / "playablerelay-init"
    destination = release.parent / "skills"
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / release.name.replace("PlayableRelay-", "playablerelay-init-", 1)
    with NamedTemporaryFile(dir=destination, suffix=".partial", delete=False) as temp:
        partial = Path(temp.name)
    try:
        with ZipFile(partial, "w") as bundle, ZipFile(release) as runtime:
            for name in ("SKILL.md", "scripts/initialize.ps1"):
                add_member(bundle, f"{skill.name}/{name}", (skill / name).read_bytes())
            for name in runtime.namelist():
                add_member(bundle, f"{skill.name}/assets/runtime/{name}", runtime.read(name))
        digest = sha256(partial.read_bytes()).hexdigest()
        partial.replace(archive)
        archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    finally:
        partial.unlink(missing_ok=True)
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    release = build(ROOT, parser.parse_args().output_dir)
    print(release)
    print(build_init_skill(ROOT, release))
