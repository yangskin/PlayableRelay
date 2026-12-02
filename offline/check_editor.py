"""Validate the editor interpreter inside the fixed project.test acceptance fixture."""

import json
from pathlib import Path
import runpy

import unreal

folder = Path(__file__).resolve().parent
lock_path = folder / "editor-python.lock.json"
lock = json.loads(lock_path.read_text(encoding="utf-8"))
version = runpy.run_path(str(folder / "check_runtime.py"))["check"](lock_path)
engine = unreal.SystemLibrary.get_engine_version()
if not engine.startswith(lock["engine_minor"] + "."):
    raise RuntimeError(f"Expected UE {lock['engine_minor']}, found {engine}")
unreal.log(f"PLAYABLERELAY_OFFLINE_EDITOR_OK python={version} engine={engine}")
