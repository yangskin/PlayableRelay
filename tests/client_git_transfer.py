"""Verify the shipped skill with real commits and Git/LFS traffic between two isolated checkouts."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import mkdtemp
from uuid import uuid4
from zipfile import ZipFile


def check(archive, evidence):
    fixture = json.loads(evidence.read_text(encoding="utf-8-sig"))
    base = Path(fixture["fixture"]).resolve(strict=True)
    assert fixture["passed"] and fixture["stopped"] and re.fullmatch(r"PlayableRelay-bootstrap-[a-f0-9]{32}", base.name)
    profile = base / "profile"
    host = profile / "PlayableRelay/gitea"
    assert host.resolve() == host and profile.resolve() == profile
    work = Path(mkdtemp(dir=base, prefix="sync-"))
    remote = fixture["first"]["gitRemote"]
    owner, repo = remote.split("/")[-2:]
    bare = host / "data/repositories" / owner / repo
    assert bare.resolve().is_relative_to(host) and bare.is_dir()
    env = dict(os.environ, LOCALAPPDATA=str(profile), GIT_CONFIG_GLOBAL=str(base / "gitconfig"),
               GCM_INTERACTIVE="Never", GIT_TERMINAL_PROMPT="0", NO_PROXY="127.0.0.1,localhost")
    for key in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        env.pop(key, None)
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    runner = [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]
    with ZipFile(archive) as bundle:
        bundle.extractall(work / "native")
    skill = work / "native/playablerelay-start/scripts/start-project.ps1"
    deploy = base / "bundle/playablerelay-init/assets/runtime/scripts/deploy.ps1"
    branch = "sync-" + uuid4().hex[:12]
    results = []

    def run(cmd, cwd, settings=env):
        return subprocess.run(cmd, cwd=cwd, env=settings, capture_output=True, timeout=180)

    def git(cwd, *args, settings=env):
        result = run(["git", *args], cwd, settings)
        assert not result.returncode, (args, result.stdout, result.stderr)
        return result.stdout.decode("utf-8").strip()

    def stop():
        result = run([*runner, deploy, "git-service", "-ServiceAction", "stop"], base)
        assert not result.returncode, result.stdout

    def action(cwd, name, *args, code=0):
        result = run([*runner, skill, "-Action", name, "-ProjectDirectory", cwd, *args], work)
        assert result.returncode == code, (name, result.stdout, result.stderr)
        data = json.loads(result.stdout)
        assert json.loads(Path(data["clientReceiptPath"]).read_bytes()) == data
        results.append(data)
        return data

    first, second = work / "creator", work / "collaborator"
    try:
        for project, alias in [(first, "relay"), (second, "origin")]:
            git(work, "clone", "--no-local", "--origin", alias, str(bare), str(project),
                settings=dict(env, GIT_LFS_SKIP_SMUDGE="1"))
            git(project, "remote", "set-url", alias, remote)
            git(project, "switch", "-c", branch)
            git(project, "config", f"branch.{branch}.remote", alias)
            git(project, "config", f"branch.{branch}.merge", f"refs/heads/{branch}")
            git(project, "config", "user.name", "")
            git(project, "config", "user.email", "")
        unrelated = first / "Design/Other changes.txt"
        unrelated.write_text("pending index content", encoding="utf-8")
        git(first, "add", "--", "Design/Other changes.txt")
        text = "Design/同步 测试.md"
        (first / text).write_text("from the creator", encoding="utf-8")
        stop()
        saved = action(first, "save-project-changes", "-FilePath", text, "-Message", "Save the creator note")
        assert saved["saveOutcome"] == "committed" and saved["gitServiceRecovery"] is None
        assert git(first, "show", "-s", "--format=%an", "HEAD") == "PlayableRelay" and git(first, "config", "user.name") == ""
        assert git(first, "diff", "--cached", "--name-only") == "Design/Other changes.txt"
        outgoing = action(first, "push-project")
        assert outgoing["status"] == "pushed" and outgoing["remoteRevision"] == saved["savedRevision"]
        assert outgoing["gitServiceRecovery"]["outcome"] == "restarted"
        assert git(work, "--git-dir", str(bare), "rev-parse", f"refs/heads/{branch}") == saved["savedRevision"]

        stop()
        fresh = work / "new copy"
        copied = action(first, "clone-project", "-Destination", fresh)
        assert copied["status"] == "cloned" and copied["remoteRevision"] == saved["savedRevision"]
        assert copied["gitServiceRecovery"]["outcome"] == "restarted" and (fresh / text).read_text("utf-8") == "from the creator"
        assert git(fresh, "remote", "get-url", "relay") == remote and not (fresh / unrelated.relative_to(first)).exists()
        assert action(first, "clone-project", "-Destination", fresh, code=1)["problem"]["code"] == "git_clone_destination"

        stop()
        received = action(second, "pull-project")
        assert received["localAfter"] == saved["savedRevision"] and (second / text).read_text("utf-8") == "from the creator"
        incoming = "Design/Incoming.md"
        asset = "Content/QA/Incoming.bin"
        (second / incoming).write_text("from another checkout", encoding="utf-8")
        (second / asset).parent.mkdir(exist_ok=True)
        rules = "Content/QA/.gitattributes"
        (second / rules).write_text("*.bin filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")
        body = os.urandom(4096)
        (second / asset).write_bytes(body)
        paths = work / "paths.json"
        paths.write_text(json.dumps([incoming, asset, rules]), encoding="utf-8")
        stop()
        published = action(second, "save-and-push", "-PathsFile", paths, "-Message", "Publish the collaborator changes")
        assert published["status"] == "pushed" and published["savedRevision"] == published["remoteRevision"]
        assert published["remoteName"] == "origin" and published["gitServiceRecovery"]["outcome"] == "restarted"
        assert "oid sha256:" in git(second, "show", "HEAD:" + asset)
        stop()
        latest = action(first, "pull-project")
        assert latest["localAfter"] == published["savedRevision"] and (first / asset).read_bytes() == body
        assert (first / incoming).read_text("utf-8") == "from another checkout"
        assert git(first, "diff", "--cached", "--name-only") == "Design/Other changes.txt"
        assert unrelated.read_text("utf-8") == "pending index content"
        new_asset_copy = work / "asset copy"
        stop()
        cloned_asset = action(second, "clone-project", "-Destination", new_asset_copy)
        assert cloned_asset["remoteRevision"] == published["savedRevision"] and (new_asset_copy / asset).read_bytes() == body
        repeat = action(second, "save-and-push", "-PathsFile", paths, "-Message", "Retry the same operation")
        assert repeat["saveOutcome"] == "unchanged" and repeat["savedRevision"] == published["savedRevision"]

        # Refuse divergent histories while retaining the newly saved local commit.
        (second / incoming).write_text("upstream revision", encoding="utf-8")
        advanced = action(second, "save-and-push", "-FilePath", incoming, "-Message", "Advance upstream")
        (first / text).write_text("local revision", encoding="utf-8")
        rejected = action(first, "save-and-push", "-FilePath", text, "-Message", "Local divergent change", code=1)
        assert rejected["problem"]["code"] == "git_transfer_failed" and rejected["savedRevision"] == git(first, "rev-parse", "HEAD")
        conflict = action(first, "pull-project", code=1)
        assert conflict["problem"]["code"] == "git_fast_forward_blocked"
        assert git(first, "rev-parse", "HEAD") == rejected["savedRevision"]
        assert git(work, "--git-dir", str(bare), "rev-parse", f"refs/heads/{branch}") == advanced["savedRevision"]
        git(second, "remote", "set-url", "--push", "origin", remote + "-different")
        assert action(second, "push-project", code=1)["problem"]["code"] == "gitea_remote_mismatch"
    finally:
        stop()
    report = work / "transfers.json"
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("CLIENT_GIT_TRANSFER_OK", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bootstrap-evidence", type=Path, required=True)
    args = parser.parse_args()
    check(args.archive, args.bootstrap_evidence)
