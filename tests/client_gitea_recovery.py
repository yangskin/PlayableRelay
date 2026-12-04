"""Run the distributed Windows skill against a stopped, disposable project_bootstrap fixture."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
from zipfile import ZipFile


def check(archive, evidence, engine):
    bootstrap = json.loads(evidence.read_text(encoding="utf-8-sig"))
    base = Path(bootstrap["fixture"]).resolve(strict=True)
    assert re.fullmatch(r"PlayableRelay-bootstrap-[a-f0-9]{32}", base.name)
    assert bootstrap["passed"] and bootstrap["stopped"]
    game = base / "game"
    profile = base / "profile"
    sdd = base / "specifications"
    host = profile / "PlayableRelay/gitea"
    assert profile.resolve() == profile and host.resolve() == host and game.resolve() == game
    registration = json.loads((host / "instance.json").read_text(encoding="utf-8-sig"))
    port = registration["port"]
    env = dict(os.environ, LOCALAPPDATA=str(profile), GIT_CONFIG_GLOBAL=str(base / "gitconfig"),
               GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never", NO_PROXY="127.0.0.1,localhost")
    windows = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    runner = [windows, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]
    with ZipFile(archive) as bundle:
        bundle.extractall(base / "native-client")
    entry = base / "native-client/playablerelay-start/scripts/start-project.ps1"
    runtime = base / "bundle/playablerelay-init/assets/runtime/scripts/deploy.ps1"
    expected_remote = bootstrap["first"]["gitRemote"]
    revision = bootstrap["first"]["gitRevision"]
    assert expected_remote.startswith(f"http://127.0.0.1:{port}/")
    results = {}

    def action(label, name="ensure-git-service", code=0, selected_engine=engine):
        report = base / f"recovery-{label}.json"
        args = [*runner, entry, "-Action", name, "-ProjectDirectory", game]
        if name == "verify-project":
            args += ["-SddSpace", sdd, "-EngineRoot", selected_engine or base / "missing-engine"]
        if label != "healthy":
            args += ["-ReportPath", report]
        run = subprocess.run(args, env=env, cwd=base, capture_output=True, timeout=1800)
        assert run.returncode == code, (label, run.returncode, run.stdout[-4000:], run.stderr[-1000:])
        result = json.loads(run.stdout)
        if label != "healthy":
            assert json.loads(report.read_text(encoding="utf-8-sig")) == result
        results[label] = result
        return result

    def git(*args):
        return subprocess.check_output(["git", "-C", game, *args], env=env, cwd=base, timeout=90).decode().strip()

    def stop():
        subprocess.run([*runner, runtime, "git-service", "-ServiceAction", "stop"], cwd=base,
                       env=env, check=True, capture_output=True, timeout=60)

    def interrupt_fixture(pid):
        expected = str((host / "bin/gitea.exe").resolve(strict=True))
        assert Path(expected).is_relative_to(profile)
        script = ("$ErrorActionPreference='Stop'; $p=Get-Process -Id ([int]$env:QA_GITEA_PID); "
                  "if ($p.Path -ine $env:QA_GITEA_EXE) { throw 'Fixture process identity changed.' }; "
                  "$p.Kill(); if (!$p.WaitForExit(10000)) { throw 'Fixture process still running.' }")
        subprocess.run([windows, "-NoProfile", "-NonInteractive", "-Command", script], cwd=base,
                       env=dict(env, QA_GITEA_PID=str(pid), QA_GITEA_EXE=expected), check=True, timeout=30)

    def verify(label):
        result = action(label, "verify-project", code=0 if engine else 2)
        assert result["status"] == ("ready" if engine else "engine-required"), result
        assert result["checks"]["gitService"] == "passed" and result["gitRevision"] == revision
        assert result["gitRemote"] == expected_remote
        return result

    try:
        with socket.socket() as foreign:
            foreign.bind(("127.0.0.1", port))
            foreign.listen()
            marker = game / "Saved/PlayableRelay/environment-ready.json"
            marker.write_text('{"status":"ready"}', encoding="utf-8")
            occupied = action("occupied", "verify-project", code=1)
            assert occupied["problem"]["code"] == "gitea_port_conflict" and not marker.exists()
            assert occupied["gitServiceRecovery"]["attempts"] == 0
            assert foreign.getsockname()[1] == port and foreign.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)

        db = host / "data/gitea.db"
        saved = db.with_suffix(".recovery-test")
        assert not saved.exists()
        db.rename(saved)
        try:
            missing = action("missing-database", code=1)
            assert missing["problem"]["code"] == "gitea_storage_incomplete" and not db.exists()
        finally:
            saved.rename(db)
        config = host / "app.ini"
        original = config.read_bytes()
        changed = original.replace(b"HTTP_ADDR = 127.0.0.1", b"HTTP_ADDR = 0.0.0.0")
        assert changed != original
        config.write_bytes(changed)
        try:
            invalid = action("other-config", code=1)
            assert invalid["problem"]["code"] == "gitea_config_mismatch" and invalid["gitServiceRecovery"]["attempts"] == 0
        finally:
            config.write_bytes(original)
        git("remote", "set-url", "relay", expected_remote + "-unexpected")
        try:
            mismatch = action("other-remote", code=1)
            assert mismatch["problem"]["code"] == "gitea_remote_mismatch"
        finally:
            git("remote", "set-url", "relay", expected_remote)

        restored = verify("stopped")["gitServiceRecovery"]
        assert restored["outcome"] == "restarted" and restored["attempts"] == 1
        healthy = action("healthy")["gitServiceRecovery"]
        assert healthy["outcome"] == "healthy" and healthy["pid"] == restored["pid"] and healthy["attempts"] == 0
        assert git("ls-remote", "--exit-code", "relay", "HEAD").split()[0] == revision
        git("lfs", "fsck")
        cache = base / "recovered-lfs"
        git("-c", f"lfs.storage={cache}", "lfs", "fetch", "relay", revision)
        oid = sha256((game / "Content/Maps/RelayStart.umap").read_bytes()).hexdigest()
        recovered = cache / "objects" / oid[:2] / oid[2:4] / oid
        assert sha256(recovered.read_bytes()).hexdigest() == oid
        # Stop the server after the healthy preflight, before the actual ls-remote.
        progress = base / "recovery-mid-operation.json"
        progress.unlink(missing_ok=True)
        with ThreadPoolExecutor(1) as pool:
            pending = pool.submit(action, "mid-operation", "verify-project", 2, None)
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and not pending.done():
                if progress.is_file() and json.loads(progress.read_text(encoding="utf-8-sig"))["status"] == "running":
                    break
                time.sleep(0.1)
            else:
                raise AssertionError("No live verifier receipt after the preflight.")
            interrupt_fixture(healthy["pid"])
            resumed = pending.result()
        assert resumed["status"] == "engine-required" and resumed["checks"]["gitService"] == "passed"
        recovery = resumed["gitServiceRecovery"]
        assert recovery["attempts"] == 1 and recovery["outcome"] == "restarted"
        assert Path(recovery["firstFailureLog"]).is_file() and recovery["firstFailureError"]
        # A local-only commit must survive an independent check with the actual remote tip intact.
        git("-c", "user.name=QA", "-c", "user.email=qa@localhost.invalid", "commit", "--allow-empty", "-m", "Unpublished QA commit")
        local_tip = git("rev-parse", "HEAD")
        try:
            diverged = action("diverged", "verify-project", code=1)
            assert diverged["stage"] == "git-service" and "differs from the local branch" in diverged["error"]
            assert diverged["gitServiceRecovery"]["attempts"] == 0 and git("rev-parse", "HEAD") == local_tip
            assert git("ls-remote", "--exit-code", "relay", "HEAD").split()[0] == revision
        finally:
            git("update-ref", git("symbolic-ref", "HEAD"), revision, local_tip)
        stop()
        with ThreadPoolExecutor(2) as pool:
            pair = list(pool.map(action, ["concurrent-a", "concurrent-b"]))
        assert len({r["gitServiceRecovery"]["pid"] for r in pair}) == 1
        assert sorted(r["gitServiceRecovery"]["attempts"] for r in pair) == [0, 1]
    finally:
        stop()
    assert json.loads((host / "instance.json").read_text(encoding="utf-8-sig")) == registration
    output = base / "client-gitea-recovery.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("CLIENT_GITEA_RECOVERY_OK", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bootstrap-evidence", type=Path, required=True)
    parser.add_argument("--engine-root", type=Path)
    args = parser.parse_args()
    check(args.archive, args.bootstrap_evidence, args.engine_root)
