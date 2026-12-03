"""Package a small acquisition Skill pinned to an existing init Skill archive."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from package import ROOT, add_member

SKILL = "playablerelay-bootstrap"


def build_bootstrap_skill(init_archive, output):
    init_archive, output = Path(init_archive), Path(output)
    match = re.fullmatch(r"playablerelay-init-([0-9A-Za-z.]+)\.zip", init_archive.name)
    if not match:
        raise ValueError("Expected a versioned playablerelay-init-<version>.zip")
    version = match.group(1)
    payload = init_archive.read_bytes()
    with ZipFile(init_archive) as bundle:
        if "playablerelay-init/SKILL.md" not in bundle.namelist():
            raise ValueError("Not a PlayableRelay init Skill archive")
        bad = bundle.testzip()
        if bad:
            raise ValueError(f"Corrupt init Skill member: {bad}")
    digest = sha256(payload).hexdigest()
    manifest = {"schema": 1, "version": version, "archive": init_archive.name,
                "sha256": digest,
                "uri": f"https://github.com/yangskin/PlayableRelay/releases/download/v{version}/{init_archive.name}"}
    files = {name: (ROOT / "skills" / SKILL / name).read_bytes()
             for name in ("SKILL.md", "scripts/acquire.ps1")}
    files["release.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    directory = output / "bootstrap"
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / f"{SKILL}-{version}.zip"
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        with ZipFile(partial, "w") as bundle:
            for name, data in sorted(files.items()):
                add_member(bundle, f"{SKILL}/{name}", data)
        checksum = sha256(partial.read_bytes()).hexdigest()
        partial.replace(archive)
        archive.with_suffix(".zip.sha256").write_bytes(f"{checksum}  {archive.name}\n".encode("ascii"))
    finally:
        partial.unlink(missing_ok=True)
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--init-archive", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    print(build_bootstrap_skill(args.init_archive, args.output_dir))
