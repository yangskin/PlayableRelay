"""Check naming defaults against the import planner and the installed CLI."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ue_asset_process import bundle_paths


def test(skill):
    script = skill / "scripts/check_asset_name.py"
    guide = (skill / "SKILL.md").read_text(encoding="utf-8")
    folder = "/Game/Studio/Garden/Props/GardenBench"
    with TemporaryDirectory() as work:
        def run(*args, error=None):
            proc = subprocess.run([sys.executable, "-I", script, *args], cwd=work,
                                  capture_output=True, check=False, timeout=10)
            result = json.loads(proc.stdout)
            assert proc.returncode == int(bool(error)), (args, result)
            if error:
                assert result["code"] == error and result["recovery"], result
            elif "--list" not in args:
                assert result["scope"] == "proposal_only" and result["nextAction"] == "check_live_references"
            return result

        defaults = run("--list")
        assert len(defaults["prefixes"]) >= 30
        assert "scripts/check_asset_name.py --list" in guide
        for kind, prefix in defaults["prefixes"].items():
            assert prefix.isascii() and prefix.isupper(), kind
            role = "_BaseColor" if kind == "texture" else ""
            run("--kind", kind, "--package", f"{folder}/{prefix}_GardenBench_Oak_01{role}")
        for key, path in bundle_paths(folder).items():
            kind = {"mesh": "static_mesh", "material": "material"}.get(key, "texture")
            run("--kind", kind, "--package", path)
        for name, error in (("SM_GardenBench.uasset", "PACKAGE_PATH"), ("../SM_Box", "PACKAGE_PATH"),
                            ("M_GardenBench", "TYPE_PREFIX"), ("SM_gardenBench", "BASE_NAME"),
                            ("SM_GardenBench_Final", "REVISION_LABEL"), ("SM_GardenBench_V2", "REVISION_LABEL")):
            run("--kind", "static_mesh", "--package", f"{folder}/{name}", error=error)
        path = f"{folder}/SM_GardenBench"
        run("--kind", "static_mesh", "--package", path, "--occupied", "/Game/Core/Other",
            "--occupied", path.lower(), error="PACKAGE_OCCUPIED")
        run("--kind", "texture", "--package", f"{folder}/T_GardenBench", error="TEXTURE_ROLE")
        run("--kind", "unsupported", "--package", path, error="UNKNOWN_KIND")
        assert not list(Path(work).iterdir())
    print("ASSET_NAMING_OK", skill)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--project", type=Path)
    project = cli.parse_args().project
    if project:
        assert ".agents/skills/unreal-asset-naming/SKILL.md" in (project / "AGENTS.md").read_text(encoding="utf-8")
    test((project / ".agents" if project else ROOT) / "skills/unreal-asset-naming")
