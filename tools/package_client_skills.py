"""Build client-specific import files around the exact released Windows runtime."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from package import ROOT, add_member

SKILL = "playablerelay-start"
PLUGIN = "playablerelay"
CATALOG = "playablerelay-clients"
VERSION = "1.0.4"
SOURCE = ROOT / "clients" / SKILL
DESCRIPTION = "Set up an Unreal Engine 5.9 workspace on Windows and save, push or pull project changes."


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def write_archive(directory, name, members):
    path = directory / f"playablerelay-{name}-{VERSION}.zip"
    with NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as file:
        partial = Path(file.name)
    try:
        with ZipFile(partial, "w") as archive:
            for member, data in sorted(members.items()):
                add_member(archive, member, data)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path


def build_clients(init_archive, output):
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
    workbuddy = dict(native)
    header = (f"version: {VERSION}\nauthor: PlayableRelay\n"
              "display_name: PlayableRelay 虚幻开发环境\ndisplay_name_en: PlayableRelay Unreal Setup\n"
              "description_zh: 通过对话搭建和验证 Windows UE 5.9 工程，保存改动、推送和拉取最新版本。\n"
              f"description_en: {DESCRIPTION}\n"
              'examples_zh: ["我是新手，帮我规划虚幻开发环境。"]\n'
              'examples_en: ["Help me prepare my Unreal workspace on Windows."]\n')
    workbuddy["SKILL.md"] = native["SKILL.md"].replace(b"---\n", ("---\n" + header).encode(), 1)
    plugin_meta = {"name": PLUGIN, "version": VERSION, "description": DESCRIPTION, "author": {"name": "PlayableRelay"}}
    skill_path = f"skills/{SKILL}/SKILL.md"
    plugin = {f"skills/{SKILL}/{name}": data for name, data in native.items()}
    plugin["plugin.json"] = encoded({
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", **plugin_meta,
        "extensions": {"com.openai": {"onboardingSkill": "./" + skill_path,
                                       "interface": {"displayName": "PlayableRelay Unreal Setup",
                                                     "shortDescription": DESCRIPTION}}}})
    catalog = {f"plugins/{PLUGIN}/{name}": data for name, data in plugin.items()}
    catalog[f"plugins/{PLUGIN}/.claude-plugin/plugin.json"] = encoded(plugin_meta)
    catalog[f"plugins/{PLUGIN}/.codex-plugin/plugin.json"] = encoded({**plugin_meta, "skills": "./skills/"})
    catalog[".agents/plugins/marketplace.json"] = encoded({
        "name": CATALOG, "interface": {"displayName": "PlayableRelay"},
        "plugins": [{"name": PLUGIN, "source": {"source": "local", "path": f"./plugins/{PLUGIN}"},
                     "policy": {"installation": "AVAILABLE"}, "category": "Developer Tools"}]})
    catalog[".claude-plugin/marketplace.json"] = encoded({
        "name": CATALOG, "owner": {"name": "PlayableRelay"}, "metadata": {"description": DESCRIPTION},
        "plugins": [{"name": PLUGIN, "source": f"./plugins/{PLUGIN}"}]})

    artifacts = []
    for name, members in (
        ("workbuddy", {f"{SKILL}/{k}": v for k, v in workbuddy.items()}),
        ("claude-skill", {f"{SKILL}/{k}": v for k, v in native.items()}),
        ("chatgpt-plugin", plugin),
        ("client-catalog", catalog),
    ):
        artifacts.append(write_archive(output, name, members))
    checksums = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in artifacts)
    (output / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
    return artifacts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist/clients")
    args = parser.parse_args()
    pin = json.loads((SOURCE / "release.json").read_text())
    for path in build_clients(args.init_archive or ROOT / "dist/skills" / pin["archive"], args.output_dir):
        print(path)
