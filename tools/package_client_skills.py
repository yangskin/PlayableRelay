"""Build client-specific import files around the exact released Windows runtime."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from package import ROOT, add_member

SKILL = "playablerelay-start"
PLUGIN = "playablerelay"
CATALOG = "playablerelay-clients"
VERSION = "1.0.5"
WORKBUDDY_MAX_BYTES = 3_000_000
SOURCE = ROOT / "clients" / SKILL
DESCRIPTION = "Set up an Unreal Engine 5.9 workspace on Windows and save, push or pull project changes."
RELEASE_SKILL_INTRO = b"""---
name: playablerelay-start
description: Set up or verify a Windows UE 5.9 workspace. Provide private Git/LFS history actions for older workspaces that lack project-local sync tools.
---

# Prepare an Unreal workspace

"""


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def write_archive(directory, name, version, members, *, max_bytes=None):
    path = directory / f"playablerelay-{name}-{version}.zip"
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as file:
        partial = Path(file.name)
    try:
        with ZipFile(partial, "w") as archive:
            for member, data in sorted(members.items()):
                add_member(archive, member, data)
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


def compress_workbuddy_init(workbuddy, pin):
    # Keep the exact release bytes, including offline examples and their manifests.
    payload = workbuddy.pop(f"assets/{pin['archive']}")
    packed = BytesIO()
    with tarfile.open(fileobj=packed, mode="w:xz", preset=9) as archive:
        entry = tarfile.TarInfo("init.zip")
        entry.size = len(payload)
        archive.addfile(entry, BytesIO(payload))
    workbuddy["assets/init.tar.xz"] = packed.getvalue()
    workbuddy["init-release.json"] = workbuddy["release.json"]
    workbuddy["release.json"] = encoded({
        "schema": 1, "version": pin["version"], "archive": "init.tar.xz",
        "sha256": sha256(packed.getvalue()).hexdigest(),
    })
    workbuddy["scripts/extract-init.ps1"] = workbuddy["scripts/acquire.ps1"]
    workbuddy["scripts/acquire.ps1"] = (SOURCE / "scripts/unpack-workbuddy.ps1").read_bytes()
    workbuddy["SKILL.md"] += b"""
## WorkBuddy package and limited connectivity

Use the installed scripts directly. Setup instructions and the complete initialization ZIP are local.
The launcher checks the compressed bundle and the original ZIP against separate SHA-256 pins.
It can use a verified local ZIP from %LOCALAPPDATA%/PlayableRelay/downloads if Windows tar lacks XZ.
Read init-release.json for the original filename and digest.

Missing external tools and MCP dependencies can still require network access. If a download fails,
identify the missing component from its receipt. Check the local downloads folder and any supplied
offline materials for the exact pinned file before retrying. Preserve the workspace and digest checks.
"""


def build_clients(init_archive, output, *, marketplace=False):
    pin = json.loads((SOURCE / "release.json").read_text())
    payload = init_archive.read_bytes()
    if init_archive.name != pin["archive"] or sha256(payload).hexdigest() != pin["sha256"]:
        raise ValueError(f"Expected the released {pin['archive']} with SHA-256 {pin['sha256']}")
    with ZipFile(init_archive) as archive:
        manifest = json.loads(archive.read("playablerelay-init/assets/runtime/release-manifest.json"))
    if manifest["version"] != pin["version"] or pin["archive"] != f"playablerelay-init-{manifest['version']}.zip":
        raise ValueError("Client pin, archive name and embedded runtime version must agree.")
    output.mkdir(parents=True, exist_ok=True)
    native = {name: (SOURCE / name).read_bytes()
              for name in ("SKILL.md", "release.json", "scripts/start-project.ps1", "scripts/git-service.ps1",
                           "scripts/git-transfer.ps1")}
    native["scripts/acquire.ps1"] = (ROOT / "skills/playablerelay-bootstrap/scripts/acquire.ps1").read_bytes()
    native[f"assets/{pin['archive']}"] = payload
    if marketplace:
        native["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    else:
        # Reproduce the pinned 1.0.5 installer with its original discovery text.
        _, marker, instructions = native["SKILL.md"].partition(b"For a previously deployed game,")
        if not marker:
            raise ValueError("The shared client instructions have changed since 1.0.5.")
        native["SKILL.md"] = RELEASE_SKILL_INTRO + marker + instructions
    workbuddy = dict(native)
    header = (f"version: {VERSION}\nauthor: PlayableRelay\n"
              "display_name: PlayableRelay 虚幻开发环境\ndisplay_name_en: PlayableRelay Unreal Setup\n"
              "description_zh: 通过对话搭建和验证 Windows UE 5.9 工程，保存改动、推送和拉取最新版本。\n"
              f"description_en: {DESCRIPTION}\n"
              'examples_zh: ["我是新手，帮我规划虚幻开发环境。"]\n'
              'examples_en: ["Help me prepare my Unreal workspace on Windows."]\n')
    version = VERSION
    interface = {"displayName": "PlayableRelay Unreal Setup", "shortDescription": DESCRIPTION}
    plugin_meta = {"name": PLUGIN, "version": version, "description": DESCRIPTION, "author": {"name": "PlayableRelay"}}
    skill_path = f"skills/{SKILL}/SKILL.md"
    plugin = {f"skills/{SKILL}/{name}": data for name, data in native.items()}
    codex_meta = {"skills": "./skills/"}
    openai = {"onboardingSkill": "./" + skill_path, "interface": interface}
    if marketplace:
        listing = json.loads((SOURCE.parent / "marketplace.json").read_text(encoding="utf-8"))
        version = listing["version"]
        header, interface = marketplace_metadata(listing)
        plugin_meta.update(version=version, description=listing["description"], author={"name": listing["publisher"]},
                           homepage=listing["websiteURL"], license="MIT")
        openai.update(interface=interface, requires_local_executor=True)
        codex_meta.update(interface=interface, requires_local_executor=True)
        plugin["assets/playablerelay.svg"] = (SOURCE.parent / "playablerelay.svg").read_bytes()
        ui = (SOURCE / "agents/openai.yaml").read_text(encoding="utf-8")
        plugin[f"skills/{SKILL}/agents/openai.yaml"] = ui.encode()
    workbuddy["SKILL.md"] = native["SKILL.md"].replace(b"---\n", ("---\n" + header).encode(), 1)
    if marketplace:
        compress_workbuddy_init(workbuddy, pin)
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
        ("workbuddy", {f"{SKILL}/{k}": v for k, v in workbuddy.items()}),
        ("claude-skill", {f"{SKILL}/{k}": v for k, v in native.items()}),
        ("chatgpt-plugin", plugin),
        ("client-catalog", catalog),
    ):
        if marketplace and name == "workbuddy":
            artifacts.append(write_archive(output, name, listing["workbuddyVersion"], members,
                                           max_bytes=WORKBUDDY_MAX_BYTES))
        else:
            artifacts.append(write_archive(output, name, version, members))
    checksums = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in artifacts)
    (output / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
    return artifacts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path)
    parser.add_argument("--marketplace", action="store_true", help="Build marketplace candidates separately from the public release.")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    pin = json.loads((SOURCE / "release.json").read_text())
    output = args.output_dir or ROOT / ("dist/marketplace" if args.marketplace else "dist/clients")
    for path in build_clients(args.init_archive or ROOT / "dist/skills" / pin["archive"], output, marketplace=args.marketplace):
        print(path)
