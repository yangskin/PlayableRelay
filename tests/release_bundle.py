"""Check both deliverables from outside the checkout, using only the Python stdlib."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL = "playablerelay-init/"
RUNTIME = SKILL + "assets/runtime/"
SOURCE_FILES = {
    "README.md": "skills/playablerelay-init/runtime-README.md",
    **{f"skills/unreal-project-sync/scripts/{name}": f"clients/playablerelay-start/scripts/{name}"
       for name in ("git-service.ps1", "git-transfer.ps1")},
}


def check_release(directory):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    release = directory / f"PlayableRelay-{version}.zip"
    skill = directory / "skills" / f"playablerelay-init-{version}.zip"
    digests = []
    for path in (release, skill):
        digest = sha256(path.read_bytes()).hexdigest()
        assert Path(str(path) + ".sha256").read_text("ascii").split() == [digest, path.name]
        digests.append(digest)

    with ZipFile(release) as bundle, ZipFile(skill) as installed:
        manifest = json.loads(bundle.read("release-manifest.json"))
        assert manifest["version"] == version and manifest["platform"] == "win-amd64"
        assert SOURCE_FILES.keys() <= manifest["files"].keys()
        members = [*manifest["files"], "release-manifest.json"]
        assert sorted(bundle.namelist()) == sorted(members)
        entries = [SKILL + "SKILL.md", SKILL + "scripts/initialize.ps1"]
        assert sorted(installed.namelist()) == sorted(entries + [RUNTIME + n for n in members])
        for name in entries:
            assert installed.read(name) == (ROOT / "skills" / name).read_bytes(), name
        for name in members:
            data = bundle.read(name)
            assert installed.read(RUNTIME + name) == data, name
            if name in manifest["files"]:
                assert sha256(data).hexdigest() == manifest["files"][name], name
                source = SOURCE_FILES.get(name, name)
                assert (ROOT / source).read_bytes() == data, name
        for name in (ROOT / "seed-files.txt").read_text("utf-8-sig").splitlines():
            assert "seed/" + name in manifest["files"], name
        example = "examples/snake-3d/"
        for name in bundle.read(example + "files.txt").decode().splitlines():
            assert example + name in manifest["files"], name
        assert example + "tasks.md" in manifest["files"]
        test_file = "Source/RelaySeed/Private/SeedPlayTest.cpp"
        assert b"PlayableRelay.Snake3D.Play" in bundle.read(example + test_file)
        assert b"PlayableRelay.Seed.Play" in bundle.read(
            "seed/Plugins/RelayChecks/Source/RelayChecks/Private/RelayChecks.cpp")
        assert sorted(p for p in members if p.startswith("seed/Content/")) == ["seed/Content/Maps/L_Empty.umap"]
        assert sorted(p for p in members if p.startswith("seed/Source/") and p.endswith((".h", ".cpp"))) == [
            "seed/Source/RelaySeed/Private/RelaySeed.cpp"]
        assert json.loads(bundle.read("seed/Design/ObjectNames.json"))["objects"] == []
        ini = bundle.read("seed/Config/DefaultEngine.ini").decode().splitlines()
        assert ini == ["[/Script/EngineSettings.GameMapsSettings]", "EditorStartupMap=/Game/Maps/L_Empty.L_Empty",
                       "GameDefaultMap=/Game/Maps/L_Empty.L_Empty"]
        bridge = "examples/drawbridge/"
        for name in bundle.read(bridge + "files.txt").decode().splitlines():
            assert bridge + name in manifest["files"], name
        for name in ("Art/Drawbridge_Source.blend", "Art/blender-validation.json", "Art/ue-validation.json",
                     "Design/BridgePlaytest.lisp", "Design/CaptureBridge.json", "Tools/Art/New-BridgeCandidate.ps1",
                     "Prototype/index.html",
                     "Content/Bridge/BP_Drawbridge.uasset", "Content/Bridge/Art/AN_Deck.uasset", "tasks.md"):
            assert bridge + name in manifest["files"], name
        # These historical editor-driving helpers stay in the source checkout;
        # shipped agents use the project's named UEEditorMCP actions instead.
        for name in ("Editor/author_bridge.py", "Editor/ensure_skeletal_material_usage.py",
                     "Tools/Art/ue_import_reimport.py", "Tools/Art/Invoke-BridgeImportCheck.ps1",
                     "Tools/Art/test_bridge_visual.py", "Tools/Art/Invoke-BridgeVisualCheck.ps1"):
            assert bridge + name not in manifest["files"], name
        for model in ("deck-v1.glb", "deck-v2.glb"):
            model_bytes = bundle.read(bridge + "Art/Exports/" + model)
            assert model_bytes[:8] == b"glTF\x02\x00\x00\x00"
            assert int.from_bytes(model_bytes[8:12], "little") == len(model_bytes)
        choice = json.loads(bundle.read(bridge + "Prototype/selected-run.json"))
        assert choice["selected"] in choice["parameters"] and choice["result"] == "success"
        for path in (ROOT / "skills").glob("unreal-*/SKILL.md"):
            assert path.relative_to(ROOT).as_posix() in manifest["files"], path
        for name in ("docs/project-api.md", "scripts/project-workspace.ps1", "scripts/dev-mcp.ps1",
                     "tools/dev_mcp_launcher.py", "tools/dev_mcp_verify.py", "tools/dev_mcp_sources.py",
                     "tools/task_memory.py", "tools/mcp_tasks.py", "tools/task_memory_identity.py", "tools/run_sop.py",
                     "tools/sop_definition.py", "tools/ue_package_playtest.py", "tools/ue_list_editor_tools.py", "tools/ue_native_mcp.py",
                     "workflows/windows-playtest.lisp", "offline/dev-mcp.lock.json",
                     "scripts/visuals.ps1", "offline/media-tools.lock.json", "offline/prepare-media-tools.ps1",
                     "docs/visual-evidence.md", "tools/ue_asset_request.py", "scripts/editor-workflow.ps1",
                     "tools/ue_mcp_workflows.py", "tools/ue_mcp_client.py", "tools/project_mcp_session.py",
                     "tools/ue_asset_contract.py", "tools/ue_asset_process.py", "tools/mcp_runtime_upgrade.py",
                     "skills/unreal-asset-reimport/scripts/animation_reimport.py",
                     "skills/unreal-asset-reimport/scripts/static_mesh_reimport.py",
                     "tools/ue_mcp_capture.py", "tools/ue_project_state.py", "tools/ue_game_entry.py", "tools/ue_play_checks.py",
                     "tools/ue_build_worker.py", "tools/ue_cpp_preflight.py",
                     "tools/ue_live_asset.inl", "tools/ue_game_entry.inl", "tools/ue_pie_observe.inl", "tools/ue_pie_generation.inl",
                     "skills/unreal-validation/references/play.md", "tools/ue_platforming_template.py", "docs/validation/agent-capture/README.md",
                     "docs/validation/agent-capture/video.mp4", "docs/validation/agent-capture/timeline.json",
                     "docs/validation/asset-visual-mcp/README.md", "docs/validation/asset-visual-mcp/reopened.png"):
            assert name in manifest["files"], name
        descriptor = json.loads(bundle.read("seed/RelaySeed.uproject"))
        assert descriptor["EngineAssociation"] == "5.9"
        plugins = {item["Name"]: item for item in descriptor["Plugins"]}
        assert len(plugins) == len(descriptor["Plugins"])
        for name in ("ModelViewViewModel", "EnhancedInput", "BlueprintToolsets", "MVVMToolset"):
            assert plugins[name]["Enabled"] is True
            expected = ["Editor"] if name.endswith(("Toolsets", "Toolset")) else None
            assert plugins[name].get("TargetAllowList") == expected, name
        map_data = bundle.read("seed/Content/Maps/L_Empty.umap")
        assert map_data[:4] == bytes.fromhex("c1 83 2a 9e"), "LFS map payload missing"
        assert b"\r\n" in bundle.read("relay.cmd")
    return digests


if __name__ == "__main__":
    with TemporaryDirectory(prefix="Relay package ") as tmp:
        working = Path(tmp)
        results = []
        for name in ("first build", "second build"):
            subprocess.run(
                [sys.executable, ROOT / "tools/package.py", "--output-dir", name],
                cwd=working, check=True,
            )
            results.append(check_release(working / name))
        assert results[0] == results[1], "Independent builds differ"
        print(f"RELEASE_BUNDLE_OK release={results[0][0]} skill={results[0][1]}")
