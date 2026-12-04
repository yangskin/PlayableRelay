"""Exercise the shipped WorkBuddy entry point in an independent Windows workspace."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile


def verify(archive, output, engine):
    output.mkdir(parents=True, exist_ok=False)
    digest = sha256(archive.read_bytes()).hexdigest()
    checksums = dict(reversed(row.split()) for row in (archive.parent / "SHA256SUMS").read_text().splitlines())
    assert checksums[archive.name] == digest
    with ZipFile(archive) as client:
        client.extractall(output / "client")
    skill = output / "client/playablerelay-start"
    pin = json.loads((skill / "release.json").read_text())
    payload = skill / "assets" / pin["archive"]
    assert sha256(payload.read_bytes()).hexdigest() == pin["sha256"]
    with ZipFile(payload) as init:
        manifest = init.read("playablerelay-init/assets/runtime/release-manifest.json")
        seed_brief = init.read("playablerelay-init/assets/runtime/seed/Design/GameBrief.md")
    assert json.loads(manifest)["version"] == pin["version"]
    project = output / "Game"
    entry = skill / "scripts/start-project.ps1"
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"

    def run(label, action, root, code=0):
        report = output / (label + ".json")
        with (output / (label + ".log")).open("wb") as log:
            result = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", entry, "-Action", action,
                                     "-ProjectDirectory", project, "-SddSpace", "Design/SDD", "-EngineRoot", root,
                                     "-ReportPath", report], cwd=output, stdout=log, stderr=subprocess.STDOUT, timeout=3500)
        assert result.returncode == code, (label, result.returncode, report)
        return json.loads(report.read_text("utf-8-sig"))

    plan = run("plan", "plan-project", engine)
    assert plan["nextAction"] == "provision-project" and plan["status"] == "planned" and not project.exists()
    missing = run("missing-engine", "provision-project", output / "absent-engine", 2)
    assert missing["status"] == "engine-required" and missing["problem"]["code"] == "engine_required"
    assert missing["checks"]["gitService"] == missing["checks"]["memory"] == "passed"
    assert missing["nextAction"] == "provision-project"
    local_status = project / "Saved/PlayableRelay/environment-ready.json"
    assert not local_status.exists()
    installed = project / ".playablerelay/runtime/release-manifest.json"
    original = installed.read_bytes()
    assert original == manifest
    # Same version and contents in JSON, different manifest bytes.
    try:
        installed.write_bytes(original + b"\n")
        rejected = run("mismatched-runtime", "verify-project", engine, 1)
        assert rejected["status"] == "failed" and rejected["stage"] == "project" and "differs" in rejected["error"]
        assert not local_status.exists()
    finally:
        installed.write_bytes(original)
    provision = run("provision", "provision-project", engine)
    ready = run("verify", "verify-project", engine)
    required = {"environment", "project", "sdd", "skills", "memory", "gitService", "build", "editorMcp", "playtest"}
    for receipt in (provision, ready):
        assert receipt["release"] == pin["version"] and receipt["status"] == "ready"
        assert receipt["runtimeManifestSha256"].lower() == sha256(manifest).hexdigest()
        assert set(receipt["checks"]) == required and set(receipt["checks"].values()) == {"passed"}
        assert Path(receipt["projectFile"]).samefile(project / "RelaySeed.uproject")
        assert Path(receipt["playtest"]["screenshot"]).is_file()
    assert provision["nextAction"] == "verify-project" and ready["nextAction"] is None
    assert ready["projectId"] == provision["projectId"] and ready["gitRemote"] == missing["gitRemote"]
    assert json.loads(local_status.read_text("utf-8-sig")) == ready
    assert (project / "Design/GameBrief.md").read_bytes() == seed_brief
    print(json.dumps({"status": "passed", "clientSha256": digest, "initSha256": pin["sha256"],
                      "release": ready["release"], "evidence": str(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("archive", "output", "engine"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    verify(args.archive.resolve(strict=True), args.output.resolve(), args.engine.resolve(strict=True))
