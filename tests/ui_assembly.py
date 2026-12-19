"""Run the evidence checkers as a creator would, with independent on-disk fixtures."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zlib

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/unreal-ui-assembly/scripts"


def png(path, shade, width=32, height=16):
    def chunk(name, payload):
        return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name + payload))

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    pixels = (b"\x00" + bytes([shade]) * width) * height
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    path.write_bytes(data)
    return sha256(data).hexdigest()


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.round = self.root / "round 1"
        self.round.mkdir()
        self.reference = png(self.root / "menu.png", 10)
        self.candidate = png(self.round / "menu.png", 20)
        self.plan = {"Menu": {"reference": "menu.png", "sha256": self.reference, "state": "idle",
                              "checks": ["focus"], "boxes": {"panel": [3, 4, 16, 10]}}}
        self.actual = {"Menu": {"candidate": "menu.png", "reviewedSha256": self.candidate, "state": "idle",
                                "boxes": {"panel": [5, 4, 16, 10]}, "checks": {"focus": True}, "issues": []}}

    def check(self, code, tool="verify_frames"):
        plan, actual = self.root / "plan.json", self.round / "actual.json"
        plan.write_text(json.dumps(self.plan), "utf-8")
        actual.write_text(json.dumps(self.actual), "utf-8")
        run = subprocess.run([sys.executable, "-B", SCRIPTS / (tool + ".py"), plan, actual],
                             cwd=self.root, capture_output=True, text=True)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)

    def test_correct_and_recapture(self):
        panel = self.actual["Menu"]["boxes"]["panel"]
        panel[0] = 6
        self.check(1)
        panel[0] = 5
        new = png(self.round / "menu.png", 30)
        self.check(1)  # stale review
        self.actual["Menu"]["reviewedSha256"] = new
        self.check(0)

    def test_reject_incomplete_evidence(self):
        for key, bad in [("issues", ["clipping"]), ("checks", {}), ("checks", {"focus": False}),
                         ("state", "disabled"), ("boxes", {}), ("boxes", {"panel": [3, 4, 16, 14]}),
                         ("boxes", {"panel": [3, 4, float("nan"), 10]}), ("candidate", "missing.png")]:
            original = self.actual["Menu"][key]
            self.actual["Menu"][key] = bad
            self.check(1)
            self.actual["Menu"][key] = original
        self.plan["Paused"] = self.plan["Menu"]
        self.check(1)
        self.actual["Paused"] = self.actual["Menu"]
        self.check(1)

    def test_original_cannot_be_candidate(self):
        self.actual["Menu"]["reviewedSha256"] = png(self.round / "menu.png", 10)
        self.check(1)
        self.actual["Menu"]["reviewedSha256"] = png(self.round / "menu.png", 11, width=33)
        self.check(1)
        (self.round / "menu.png").write_bytes(b"invalid")
        self.check(1)

    def test_texture_checks(self):
        use = {"layout": [16, 8], "render": [16, 8], "evidence": "menu.png"}
        self.plan = {"Icon": {"png": "menu.png", "pixels": [32, 16], "sha256": self.reference,
                              "texture": "/Game/UI/T_Icon", "uses": {"Menu": {"target": [16, 8]}}}}
        observed = {"texture": "/Game/UI/T_Icon", "first": [16, 8], "loaded": [32, 16], "uses": {"Menu": use}}
        self.actual = {"Icon": observed}
        self.check(0, "verify_textures")
        del use["render"]
        self.check(2, "verify_textures")
        observed["loaded"] = [16, 8]
        self.check(1, "verify_textures")
        observed["loaded"] = [32, 16]
        use["render"] = [18, 6]
        self.check(1, "verify_textures")
        self.plan["Icon"]["uses"]["Menu"].update(mode="intentional", reason="designed stretch")
        self.check(0, "verify_textures")
        del observed["loaded"]
        self.check(2, "verify_textures")


if __name__ == "__main__":
    unittest.main()
