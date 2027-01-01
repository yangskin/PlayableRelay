"""Build client-specific import files around the exact released Windows runtime."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import lzma
import re
from pathlib import Path
import tarfile
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from package import ROOT, add_member

SKILL = "playablerelay-start"
PLUGIN = "playablerelay"
CATALOG = "playablerelay-clients"
WORKBUDDY_MAX_BYTES = 3_000_000
SOURCE = ROOT / "clients" / SKILL
LISTING = json.loads((SOURCE.parent / "marketplace.json").read_text(encoding="utf-8"))
VERSION = LISTING["version"]


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def write_archive(directory, name, version, members, *, max_bytes=None):
    path = directory / f"playablerelay-{name}-{version}.zip"
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as file:
        partial = Path(file.name)
    try:
        with ZipFile(partial, "w") as archive:
            for member, data in sorted(members.items()):
                # Leave the pinned payload intact. Compress only WorkBuddy's text files.
                compress = name == "workbuddy" and not member.endswith(".xz")
                add_member(archive, member, data, compression=ZIP_DEFLATED if compress else ZIP_STORED)
        if max_bytes is not None and partial.stat().st_size > max_bytes:
            raise ValueError(f"{name} exceeds the {max_bytes} byte marketplace limit")
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path


def marketplace_metadata(listing):
    fields = {
        "version": listing["workbuddyVersion"], "author": listing["publisher"],
        "display_name": listing["displayNameZh"], "display_name_en": listing["displayName"],
        "description_zh": listing["descriptionZh"], "description_en": listing["description"],
        "examples_zh": listing["examplesZh"], "examples_en": listing["examplesEn"],
    }
    # JSON strings and arrays are valid YAML, including colons and quotes in examples.
    header = "".join(f"{key}: {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items())
    interface = {key: listing[key] for key in (
        "displayName", "shortDescription", "longDescription", "websiteURL", "supportURL")}
    interface.update(developerName=listing["publisher"], category="Developer Tools", capabilities=[],
                     defaultPrompt=listing["examplesEn"], logo="./assets/playablerelay.svg",
                     composerIcon="./assets/playablerelay.svg")
    return header, interface


def workbuddy_prompt_resources(text):
    """Collect local file and skill references visible before project setup."""
    text = re.sub(r"https?://[^\s)]+", "", text.replace("\\", "/"))
    paths = set(re.findall(r"[\w./-]+\.(?:md|cmd)\b", text, re.I))
    paths.update(f"skills/{skill}/SKILL.md" for skill in re.findall(r"\bunreal-[a-z0-9-]+\b", text, re.I))
    return {path.removeprefix("./") for path in paths}


def check_workbuddy_resources(members):
    """Check the visible skill root, without looking inside the runtime payload."""
    text = members["SKILL.md"].decode("utf-8").replace("\\", "/")
    paths = set(re.findall(r"(?<![\w/-])(?:\./)?((?:scripts|assets|references|docs)/[\w./-]+\.[\w-]+)", text))
    paths.update(workbuddy_prompt_resources(text))
    paths.update(("scripts/initialize.ps1", "scripts/start-project.ps1", "scripts/acquire.ps1",
                  "scripts/extract-init.ps1", "scripts/fetch-release.ps1", "scripts/RelayInitReader.cs", "scripts/install-xz.ps1",
                  "assets/init.tar.xz", "init-release.json", "release.json"))
    missing = sorted(path for path in paths if not members.get(path))
    if missing:
        raise ValueError("WorkBuddy skill missing resources: " + ", ".join(missing))


def compress_workbuddy_init(workbuddy, pin):
    # Keep the exact release bytes, including offline examples and their manifests.
    payload = workbuddy.pop(f"assets/{pin['archive']}")
    # The verified runtime already ships these two scripts. Reuse them after
    # extraction so the WorkBuddy ZIP stays within its 3 MB upload limit.
    launcher = "scripts/start-project.ps1"
    # Only a real deployment may install XZ. Plans, verification and history can reuse it.
    call = b"$receipt = & $ps"
    if workbuddy[launcher].count(call) != 1 or workbuddy[launcher].count(b"-Destination $initDirectory") != 1:
        raise ValueError("Review the WorkBuddy deployment entry point.")
    workbuddy[launcher] = workbuddy[launcher].replace(
        call, b"$xzOptions = @()\n    if ($Action -eq 'provision-project') { $xzOptions += '-InstallXz' }\n    " + call
    ).replace(b"-Destination $initDirectory", b"-Destination $initDirectory @xzOptions")
    with ZipFile(BytesIO(payload)) as init:
        for name in ("git-service.ps1", "git-transfer.ps1"):
            module = f"skills/unreal-project-sync/scripts/{name}"
            source = f"Join-Path $PSScriptRoot '{name}'".encode()
            if (init.read(f"playablerelay-init/assets/runtime/{module}") != workbuddy.pop(f"scripts/{name}")
                    or workbuddy[launcher].count(source) != 1):
                raise ValueError(f"Check the bundled project sync module and launcher for {name}")
            workbuddy[launcher] = workbuddy[launcher].replace(source, f"Join-Path $runtime '{module}'".encode())
    raw = BytesIO()
    with tarfile.open(fileobj=raw, mode="w:") as archive:
        entry = tarfile.TarInfo("init.zip")
        entry.size = len(payload)
        archive.addfile(entry, BytesIO(payload))
    # Tune the LZMA2 context for the mix of scripts and precompressed media.
    packed = lzma.compress(raw.getvalue(), filters=[
        {"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "lc": 4, "pb": 0},
    ])
    workbuddy["assets/init.tar.xz"] = packed
    workbuddy["init-release.json"] = workbuddy["release.json"]
    workbuddy["release.json"] = encoded({
        "schema": 1, "version": pin["version"], "archive": "init.tar.xz",
        "sha256": sha256(packed).hexdigest(),
    })
    workbuddy["scripts/extract-init.ps1"] = workbuddy["scripts/acquire.ps1"]
    workbuddy["scripts/acquire.ps1"] = (SOURCE / "scripts/unpack-workbuddy.ps1").read_bytes()
    workbuddy["scripts/RelayInitReader.cs"] = (SOURCE / "scripts/RelayInitReader.cs").read_bytes()
    workbuddy["scripts/install-xz.ps1"] = (SOURCE / "scripts/install-xz.ps1").read_bytes()
    workbuddy["scripts/initialize.ps1"] = (SOURCE / "scripts/initialize.ps1").read_bytes()
    # WorkBuddy ships a compressed archive. Replace only the ZIP-specific closing paragraph.
    body, marker, tail = workbuddy["SKILL.md"].rpartition(b"After setup, use the project-local")
    if not marker or b"\n" in tail.strip() or b"scripts/acquire.ps1" not in tail:
        raise ValueError("Review the WorkBuddy setup instructions against the shared skill.")
    workbuddy["SKILL.md"] = body + b"""After setup, follow the project's own instructions for development and removal.

For environment tools only, run `scripts/initialize.ps1 -Action agent-setup -PlanOnly` with Windows
PowerShell 5.1. Omit -PlanOnly only for an authorized installation. Use `scripts/start-project.ps1`
for project setup and verification. Both launchers verify the bundled `assets/init.tar.xz` and the
original ZIP. If tar is missing or cannot read XZ, deployment installs verified XZ Utils 5.8.5
for this user. Plans use existing tools or the bundled offline reader. For offline installation
put xz-5.8.5-windows.zip in the installer directory or run scripts/install-xz.ps1 -Offline
-InstallerDirectory DIR. If both readers fail, the launcher can fetch the pinned ZIP. For offline recovery,
set PLAYABLERELAY_OFFLINE=1 and place the original ZIP named in init-release.json beside
that manifest. Stop on a hash mismatch.
"""
    check_workbuddy_resources(workbuddy)


def prepare_skills(init_archive):
    """Prepare the shared skills from the verified initialization archive."""
    pin = json.loads((SOURCE / "release.json").read_text())
    payload = init_archive.read_bytes()
    if init_archive.name != pin["archive"] or sha256(payload).hexdigest() != pin["sha256"]:
        raise ValueError(f"Expected the released {pin['archive']} with SHA-256 {pin['sha256']}")
    with ZipFile(init_archive) as archive:
        manifest = json.loads(archive.read("playablerelay-init/assets/runtime/release-manifest.json"))
    if manifest["version"] != pin["version"] or pin["archive"] != f"playablerelay-init-{manifest['version']}.zip":
        raise ValueError("Client pin, archive name and embedded runtime version must agree.")
    native = {name: (SOURCE / name).read_bytes()
              for name in ("SKILL.md", "references/legacy-sync.md", "release.json", "scripts/start-project.ps1", "scripts/git-service.ps1",
                           "scripts/git-transfer.ps1")}
    native["scripts/acquire.ps1"] = (ROOT / "skills/playablerelay-bootstrap/scripts/acquire.ps1").read_bytes()
    native["scripts/fetch-release.ps1"] = (ROOT / "offline/fetch-release.ps1").read_bytes()
    native[f"assets/{pin['archive']}"] = payload
    native["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    header, interface = marketplace_metadata(LISTING)
    workbuddy = dict(native)
    workbuddy["SKILL.md"] = native["SKILL.md"].replace(b"---\n", ("---\n" + header).encode(), 1)
    compress_workbuddy_init(workbuddy, pin)
    return native, {f"{SKILL}/{k}": v for k, v in workbuddy.items()}, interface


def build_clients(init_archive, output):
    native, workbuddy, interface = prepare_skills(init_archive)
    output.mkdir(parents=True, exist_ok=True)
    plugin_meta = {"name": PLUGIN, "version": VERSION, "description": LISTING["description"],
                   "author": {"name": LISTING["publisher"]}, "homepage": LISTING["websiteURL"], "license": "MIT"}
    skill_path = f"skills/{SKILL}/SKILL.md"
    plugin = {f"skills/{SKILL}/{name}": data for name, data in native.items()}
    codex_meta = {"skills": "./skills/", "interface": interface, "requires_local_executor": True}
    openai = {"onboardingSkill": "./" + skill_path, "interface": interface, "requires_local_executor": True}
    plugin["assets/playablerelay.svg"] = (SOURCE.parent / "playablerelay.svg").read_bytes()
    ui = (SOURCE / "agents/openai.yaml").read_text(encoding="utf-8")
    plugin[f"skills/{SKILL}/agents/openai.yaml"] = ui.encode()
    plugin["plugin.json"] = encoded({
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", **plugin_meta,
        "extensions": {"com.openai": openai}})
    catalog = {f"plugins/{PLUGIN}/{name}": data for name, data in plugin.items()}
    catalog[f"plugins/{PLUGIN}/.claude-plugin/plugin.json"] = encoded(plugin_meta)
    catalog[f"plugins/{PLUGIN}/.codex-plugin/plugin.json"] = encoded({**plugin_meta, **codex_meta})
    catalog[".agents/plugins/marketplace.json"] = encoded({
        "name": CATALOG, "interface": {"displayName": "PlayableRelay"},
        "plugins": [{"name": PLUGIN, "source": {"source": "local", "path": f"./plugins/{PLUGIN}"},
                     "policy": {"installation": "AVAILABLE"}, "category": "Developer Tools"}]})
    catalog[".claude-plugin/marketplace.json"] = encoded({
        "name": CATALOG, "owner": plugin_meta["author"], "metadata": {"description": plugin_meta["description"]},
        "plugins": [{"name": PLUGIN, "source": f"./plugins/{PLUGIN}"}]})

    artifacts = []
    for name, members in (
        ("workbuddy", workbuddy),
        ("claude-skill", {f"{SKILL}/{k}": v for k, v in native.items()}),
        ("chatgpt-plugin", plugin),
        ("client-catalog", catalog),
    ):
        if name == "workbuddy":
            artifacts.append(write_archive(output, name, LISTING["workbuddyVersion"], members,
                                           max_bytes=WORKBUDDY_MAX_BYTES))
        else:
            artifacts.append(write_archive(output, name, VERSION, members))
    checksums = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in artifacts)
    (output / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
    return artifacts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path)
    parser.add_argument("--marketplace", action="store_true", help="Write identical release packages to dist/marketplace.")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    pin = json.loads((SOURCE / "release.json").read_text())
    output = args.output_dir or ROOT / ("dist/marketplace" if args.marketplace else "dist/clients")
    for path in build_clients(args.init_archive or ROOT / "dist/skills" / pin["archive"], output):
        print(path)
