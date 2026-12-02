"""Repository entrypoint for the packaged Blender validation helper."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parents[1] / 'examples/drawbridge/Tools/Art/Test-BridgeBlender.py'))
