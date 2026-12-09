"""Unpack and run a released drawbridge on Windows. Requires CPython 3.11, no editor."""

import argparse
import base64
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


def measure_frame_pixels(program, **paths):
    env = os.environ.copy()
    env.update({key: str(path.resolve()) for key, path in paths.items()})
    script = "$ErrorActionPreference='Stop'\nAdd-Type -AssemblyName System.Drawing\n" + program
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    completed = subprocess.run(
        [str(powershell), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, text=True, env=env, timeout=60,
    )
    if completed.returncode:
        raise RuntimeError(f"Could not inspect screenshot pixels: {completed.stderr.strip()}")
    return json.loads(completed.stdout)


def analyze_startup_frame(image):
    """Catch an empty scene even when the game HUD renders correctly."""
    counts = measure_frame_pixels(r"""
$bitmap = [Drawing.Bitmap]::new($env:RELAY_SCENE_FRAME)
try {
    if ($bitmap.Width -ne 1024 -or $bitmap.Height -ne 576) { throw 'Expected a 1024x576 startup screenshot.' }
    $lit = 0; $count = 0
    $colors = [Collections.Generic.HashSet[int]]::new()
    for ($y=144; $y -lt 544; $y+=8) {
        for ($x=4; $x -lt $bitmap.Width; $x+=8) {
            $p = $bitmap.GetPixel($x,$y); $count++
            if ([Math]::Max([int]$p.R,[Math]::Max([int]$p.G,[int]$p.B)) -ge 32) {
                $lit++
                [void]$colors.Add((($p.R -shr 5)*64) + (($p.G -shr 5)*8) + ($p.B -shr 5))
            }
        }
    }
    @{samples=$count; lit=$lit; colorBins=$colors.Count} | ConvertTo-Json -Compress
} finally { $bitmap.Dispose() }
""", RELAY_SCENE_FRAME=image)
    # This startup fixture has two illuminated banks on a dark background.
    # The low-scalability renderer legitimately uses very few colors.
    counts["status"] = "passed" if counts["lit"] >= counts["samples"] * 0.05 and counts["colorBins"] >= 2 else "failed"
    return counts


def analyze_drawbridge_frames(open_image, crossed_image):
    """Sample the fixed replay camera's bridge deck, using Windows System.Drawing."""
    program = r"""
$results = @()
foreach ($item in @(@($env:RELAY_OPEN_FRAME,520,740),@($env:RELAY_CROSSED_FRAME,190,420))) {
    $bitmap = [Drawing.Bitmap]::new([string]$item[0])
    try {
        if ($bitmap.Width -ne 1024 -or $bitmap.Height -ne 576) { throw 'Expected 1024x576 replay screenshots.' }
        $warm = 0; $count = 0
        for ($y=355; $y -le 390; $y+=3) {
            for ($x=[int]$item[1]; $x -le [int]$item[2]; $x+=3) {
                $pixel=$bitmap.GetPixel($x,$y); $count++
                if ($pixel.R -ge 90 -and $pixel.R -ge ($pixel.G+12) -and $pixel.G -ge ($pixel.B+8)) { $warm++ }
            }
        }
        $results += @{warm=$warm; samples=$count; ratio=[Math]::Round($warm/[double]$count,4)}
    } finally { $bitmap.Dispose() }
}
ConvertTo-Json -Compress -InputObject @($results)
"""
    metrics = measure_frame_pixels(program, RELAY_OPEN_FRAME=open_image, RELAY_CROSSED_FRAME=crossed_image)
    if len(metrics) != 2:
        raise RuntimeError("Expected two bridge screenshot measurements.")
    return {
        "status": "passed" if all(item["ratio"] >= 0.20 for item in metrics) else "failed",
        "method": "fixed 1024x576 bridge regions; warm pixels >= 20%",
        "open": metrics[0], "crossed": metrics[1],
    }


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
    elif args.renderer in ("warp", "warp-d3d11"):
        rhi = "-d3d11" if args.renderer == "warp-d3d11" else "-d3d12"
        cmd.extend([rhi, "-warp", "-AllowSoftwareRendering"])
    if args.replay:
        if args.renderer == "null":
            raise ValueError("Replay requires a renderer for the checked screenshots.")
        cmd.extend(["-RelayBridgeReplay", f"-RelayBridgeEvidence={replay_dir}", "-benchmark", "-fps=30"])
    else:
        # UE queues each DEFER for the following engine tick. The first WARP
        # frame can contain only the HUD while the world starts rendering.
        cmd.extend(["-seconds=24", "-ExecCmds=" + "DEFER " * 8 + "Shot"])
    start = time.monotonic()
    with subprocess.Popen(cmd, cwd=folder, creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            exit_code = process.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            raise
    content = log.read_text("utf-8-sig", errors="replace")
    if exit_code or f"Game class is '{args.game_mode}'" not in content or f"Bringing World {args.map}." not in content:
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
        result["gameplay"] = {"status": "passed", "footOnDeck": True, "crossed": True}
        images = [records[0].parent / name for name in ("bridge-open.png", "crossed.png")]
    else:
        images = sorted(user_dir.glob("Saved/Screenshots/Windows/ScreenShot*.png"))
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
    if not args.replay and args.renderer != "null":
        result["scene"] = analyze_startup_frame(images[-1])
        if result["scene"]["status"] != "passed":
            result["status"] = "failed"
            result["error"] = "Startup screenshot lacks visible world geometry below the HUD. Inspect the frame and game.log."
    if args.replay:
        result["visual"] = analyze_drawbridge_frames(images[0], images[1])
        if result["visual"]["status"] != "passed":
            result["status"] = "failed"
            result["error"] = "Bridge deck did not show enough warm-colored pixels; inspect both screenshots and game.log."
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--renderer", choices=("default", "null", "warp", "warp-d3d11"), default="default")
    parser.add_argument("--game-mode", default="DrawbridgeGameMode", help="Expected GameMode class in the startup log.")
    parser.add_argument("--map", default="/Game/Maps/RelayStart", help="Expected startup world package.")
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
