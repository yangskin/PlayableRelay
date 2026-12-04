"""Ship the field SOP and its PowerShell entry points with the same verified init Skill."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from package import ROOT, add_member, build, build_init_skill


SKILL_NAME = "playablerelay-remote-deploy"
FIELD_FILES = (
    "SKILL.md",
    "references/deployment-sop.md",
    "references/remote-incidents.md",
    "scripts/Invoke-RelayRemoteDeployment.ps1",
    "scripts/Expand-RelayVerifiedInitSkill.ps1",
    "scripts/Install-RelayWorkBuddyProjectSkill.ps1",
    "scripts/Get-RelayDeploymentIncident.ps1",
    "scripts/Get-RelayClientQuotaStatus.ps1",
    "scripts/Transfer-RelayEvidence.ps1",
    "scripts/Test-RelayPrivateGitRestore.ps1",
    "scripts/Watch-RelayGitService.ps1",
    "scripts/Test-RelayOfflineProject.ps1",
    "scripts/offline-sandbox/verify.py",
    "scripts/offline-sandbox/probe.py",
    "scripts/offline-sandbox/launcher.cpp",
    "scripts/Export-RelayDeploymentEvidence.ps1",
)


def build_remote_skill(output, field_revision=None):
    if field_revision is not None and (type(field_revision) is not int or field_revision < 1):
        raise ValueError("Field revision must be a positive integer")
    runtime = build(ROOT, output)
    init = build_init_skill(ROOT, runtime)
    directory = output / "operations"
    directory.mkdir(parents=True, exist_ok=True)
    basename = init.stem.replace("playablerelay-init", SKILL_NAME, 1)
    if field_revision is not None:
        basename += f"-field.{field_revision}"
    archive = directory / f"{basename}.zip"
    files = {name: (ROOT / "skills" / SKILL_NAME / name).read_bytes() for name in FIELD_FILES}
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    checksum = init.with_suffix(".zip.sha256")
    files[f"assets/{init.name}"] = init.read_bytes()
    init_digest = sha256(files[f"assets/{init.name}"]).hexdigest()
    if init_digest != checksum.read_text("ascii").split()[0]:
        raise ValueError("The packaged init Skill differs from its published digest")
    files[f"assets/{checksum.name}"] = f"{init_digest}  {init.name}\n".encode("ascii")
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        with ZipFile(partial, "w") as bundle:
            for name, data in sorted(files.items()):
                add_member(bundle, f"{SKILL_NAME}/{name}", data)
        with ZipFile(partial) as bundle:
            for name, data in files.items():
                if bundle.read(f"{SKILL_NAME}/{name}") != data:
                    raise ValueError(f"Incorrect remote Skill member: {name}")
        digest = sha256(partial.read_bytes()).hexdigest()
        partial.replace(archive)
        archive.with_suffix(".zip.sha256").write_bytes(f"{digest}  {archive.name}\n".encode("ascii"))
    finally:
        partial.unlink(missing_ok=True)
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--field-revision", type=int, help="Publish a follow-up operations bundle for the same initialization release")
    args = parser.parse_args()
    print(build_remote_skill(args.output_dir, args.field_revision))
