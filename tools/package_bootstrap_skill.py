"""Package a small acquisition Skill pinned to an existing init Skill archive."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile
from urllib.parse import urlsplit

from package import ROOT, add_member

SKILL = "playablerelay-bootstrap"


def build_bootstrap_skill(init_archive, output, release_uri=None):
    init_archive, output = Path(init_archive), Path(output)
    match = re.fullmatch(r"playablerelay-init-([0-9A-Za-z.]+)\.zip", init_archive.name)
    if not match:
        raise ValueError("Expected a versioned playablerelay-init-<version>.zip")
    version = match.group(1)
    if release_uri:
        parsed = urlsplit(release_uri)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Expected an HTTPS release URI without embedded credentials")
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
                "uri": release_uri or
                f"https://github.com/yangskin/PlayableRelay/releases/download/v{version}/{init_archive.name}"}
    files = {name: (ROOT / "skills" / SKILL / name).read_bytes()
             for name in ("SKILL.md", "scripts/acquire.ps1")}
    files["scripts/fetch-release.ps1"] = (ROOT / "offline/fetch-release.ps1").read_bytes()
    files["release.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    return write_skill(output / "bootstrap", f"{SKILL}-{version}.zip", SKILL, files)


def write_skill(directory, filename, name, members):
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / filename
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        with ZipFile(partial, "w") as bundle:
            for member, data in sorted(members.items()):
                add_member(bundle, f"{name}/{member}", data)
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
    parser.add_argument("--release-uri", help="HTTPS URL of the pinned ZIP on the distribution mirror.")
    args = parser.parse_args()
    print(build_bootstrap_skill(args.init_archive, args.output_dir, args.release_uri))
