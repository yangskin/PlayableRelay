"""Unpack and run a released drawbridge on Windows. Requires CPython 3.11, no editor."""

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path, PureWindowsPath
import struct
import subprocess
import sys
import time
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from run_sop import check_delivery


def validate_skeletal_material_usage(content):
    """Reject the packaged-game shader fallback observed for the bridge."""
    lines = content.splitlines()
    problems = [line for line in lines if (
        "LogMaterial:" in line and "SkeletalMesh" in line
        and ("/Game/Bridge/Art/M_DeckWood" in line or "/Game/Bridge/Art/M_DeckIron" in line)
        and ("usage flag" in line.lower() or "missing usage" in line.lower())
    ) or (
        "LogSkeletalMesh:" in line and "missing usage flag" in line.lower()
        and "/Game/Bridge/Art/SK_Deck" in line
    )]
    if problems:
        raise RuntimeError(
            "Packaged bridge materials lack the SkeletalMesh usage flag. "
            "Enable and save it on M_DeckWood/M_DeckIron, then recook; inspect game.log."
        )


def run(args):
    archive = args.archive.resolve(strict=True)
    target = args.evidence.resolve()
    with ZipFile(archive) as bundle:
        manifest = json.loads(bundle.read("playtest-manifest.json"))
        digest = check_delivery(archive, args.revision, manifest["project"])
        if digest != args.sha256.lower():
            raise ValueError("The ZIP digest does not match the intended delivery.")
        for name in bundle.namelist():
            entry = PureWindowsPath(name)
            if entry.drive or entry.root or ".." in entry.parts or ":" in name:
                raise ValueError(f"Invalid delivery path: {name}")
        folder = target / "game"
        bundle.extractall(folder)
    executable = folder / manifest["launcher"]
    log = target / "game.log"
    user_dir = target / "user"
    replay_dir = target / "replay"
    cmd = [str(executable), "-unattended", "-NoSplash", "-NoSound", "-RenderOffscreen", "-windowed",
           "-ResX=1024", "-ResY=576", f"-UserDir={user_dir}", f"-abslog={log}"]
    if args.renderer == "null":
        cmd.append("-NullRHI")
    elif args.renderer == "warp":
        cmd.extend(["-d3d12", "-warp", "-AllowSoftwareRendering"])
    if args.replay:
        if args.renderer == "null":
            raise ValueError("Replay requires a renderer for the checked screenshots.")
        cmd.extend(["-RelayBridgeReplay", f"-RelayBridgeEvidence={replay_dir}", "-benchmark", "-fps=30"])
    else:
        cmd.extend(["-seconds=12", "-ExecCmds=Shot"])
    start = time.monotonic()
    with subprocess.Popen(cmd, cwd=folder, creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            exit_code = process.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            raise
    content = log.read_text("utf-8-sig", errors="replace")
    if exit_code or "Game class is 'DrawbridgeGameMode'" not in content or "Bringing World /Game/Maps/RelayStart" not in content:
        raise RuntimeError(f"Standalone did not load the expected game, exit={exit_code}. Inspect {log}")
    result = {"status": "passed", "revision": args.revision, "sha256": digest, "launcher": executable.name,
              "renderer": args.renderer, "exit": exit_code, "elapsedSeconds": round(time.monotonic() - start, 1)}
    if args.replay:
        validate_skeletal_material_usage(content)
        records = list(replay_dir.glob("*/result.json"))
        if len(records) != 1:
            raise RuntimeError("Expected one result from the packaged game's replay.")
        play = json.loads(records[0].read_text("utf-8-sig"))
        if play.get("status") != "passed" or not play.get("footOnDeck") or not play.get("crossed"):
            raise RuntimeError(f"Packaged input replay failed: {play}")
        result["replay"] = play
        images = [records[0].parent / name for name in ("bridge-open.png", "crossed.png")]
    else:
        images = list(user_dir.rglob("*.png"))
    if args.renderer != "null" and not images:
        raise RuntimeError("The game did not capture an actual rendered frame.")
    screenshots = {}
    for path in images:
        with path.open("rb") as file:
            header = file.read(24)
            if header[:8] != bytes.fromhex("89504e470d0a1a0a"):
                raise ValueError(f"Invalid PNG: {path.name}")
            width, height = struct.unpack(">II", header[16:24])
            file.seek(0)
            screenshots[path.relative_to(target).as_posix()] = {
                "width": width, "height": height, "sha256": file_digest(file, "sha256").hexdigest()}
    result["screenshots"] = screenshots
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--renderer", choices=("default", "null", "warp"), default="default")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    if os.name != "nt":
        parser.exit(1, "Use a Windows test machine.\n")
    try:
        args.evidence.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        parser.exit(1, f"Cannot create a new evidence directory: {exc}\n")
    try:
        report = run(args)
    except Exception as exc:
        report = {"status": "failed", "error": str(exc), "revision": args.revision}
    (args.evidence / "standalone.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))
    sys.exit(0 if report["status"] == "passed" else 1)
