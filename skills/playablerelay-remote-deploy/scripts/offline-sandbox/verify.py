"""Run A03 from the disposable, hand-tuned Windows seed produced by tests/acceptance.ps1."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from uuid import uuid4
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run(args, cwd, env=None):
    return subprocess.run([str(arg) for arg in args], cwd=cwd, env=env, check=True)


def verify(acceptance, materials, evidence_directory):
    work = Path(tempfile.mkdtemp(prefix="Relay-A03-", dir=evidence_directory))
    report = {"status": "failed", "stage": "fixture", "directory": str(work)}
    profile = None
    try:
        accepted = read(acceptance / "acceptance.json")
        source = Path(accepted["recoveryDirectory"])
        release = acceptance / "release"
        if (source.parent.resolve() != acceptance or not source.name.startswith("Restored Game")
                or accepted["stages"].get("recover independent checkout with LFS bodies") != "passed"):
            raise ValueError("Expected the independent seed recovery from acceptance.ps1")
        if digest(Path(accepted["zip"])) != accepted["sha256"].lower():
            raise ValueError("Accepted release archive has changed")
        run([release / "relay.cmd", "verify"], acceptance)
        report["releaseSha256"] = accepted["sha256"].lower()
        engine = Path(accepted["engineRoot"])
        host = Path(tempfile.mkdtemp(prefix="Relay-A03-broker-"))
        vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        vs = subprocess.check_output([str(vswhere), "-latest", "-products", "*", "-requires",
                                      "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property",
                                      "installationPath"], text=True).strip()
        vcvars = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
        if not vcvars.is_file():
            raise FileNotFoundError("MSVC x64 build tools are required on the QA host")
        shutil.copy2(HERE / "launcher.cpp", host)
        (host / "build.cmd").write_text(f'@echo off\ncall "{vcvars}" >nul\nif errorlevel 1 exit /b 1\n'
                                        'cl /nologo /EHsc /MT launcher.cpp /Fe:qa-launch.exe\n', encoding="mbcs")
        run(["cmd.exe", "/d", "/c", "build.cmd"], host)
        launcher = host / "qa-launch.exe"
        profile_name = "RelayOffline." + uuid4().hex
        sid = subprocess.check_output([str(launcher), "create", profile_name], text=True).strip()
        profile = profile_name
        if not re.fullmatch(r"S-1-15-2-(?:\d+-)*\d+", sid):
            raise ValueError("Unexpected AppContainer SID")
        run(["icacls.exe", work, "/grant", f"*{sid}:(OI)(CI)(M)"], host)
        run(["icacls.exe", work, "/setintegritylevel", "(OI)(CI)L"], host)

        report["stage"] = "prepare"
        local = work / "profile"
        runtimes = local / "PlayableRelay/runtimes"
        runtimes.mkdir(parents=True)
        # The host also executes these binaries during setup. Use normal integrity for them.
        run(["icacls.exe", runtimes, "/setintegritylevel", "(OI)(CI)M"], host)
        tool = read(release / "offline/tool-python.lock.json")["standalone_archive"]
        uv = read(release / "offline/uv.lock.json")
        for lock, name, executable in ((tool, "python", "python.exe"), (uv, "uv", "uv.exe")):
            archive = materials / lock["filename"]
            if digest(archive) != lock["sha256"]:
                raise ValueError(f"Invalid offline material: {archive.name}")
            dest = runtimes / f'{name}-{lock["version"]}'
            with ZipFile(archive) as bundle:
                if name == "python":
                    bundle.extractall(dest)
                else:
                    member, = [p for p in bundle.namelist() if p.split("/")[-1] == executable]
                    dest.mkdir()
                    (dest / executable).write_bytes(bundle.read(member))
            if digest(dest / executable) != lock["executable_sha256"]:
                raise ValueError(f"Unexpected executable: {executable}")
        python = runtimes / f'python-{tool["version"]}' / "python.exe"
        fixture = work / "game"
        run(["git", "clone", "--no-local", "--", source, fixture], host)
        run(["git", "-C", fixture, "lfs", "pull"], host)
        project = fixture / "RelaySeed.uproject"
        ps51 = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0"
        env = dict(os.environ, LOCALAPPDATA=str(local), PSModulePath=str(ps51 / "Modules"))
        run([ps51 / "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", release / "scripts/dev-mcp.ps1",
             "-Action", "Configure", "-Project", project, "-EngineRoot", engine,
             "-InstallerDirectory", materials, "-Offline"], host, env)
        # Use the exact descriptor and Editor modules that passed the independent seed test.
        shutil.copy2(source / project.name, project)
        for relative in ("Binaries", "Plugins/UEEditorMCP/Binaries"):
            shutil.copytree(source / relative, fixture / relative, dirs_exist_ok=True)
        for filename in ("check_runtime.py", "tool-python.lock.json"):
            shutil.copy2(release / "offline" / filename, work)
        shutil.copy2(HERE / "probe.py", work)
        for name in ("scratch", "roaming", "ddc"):
            (work / name).mkdir()
        params = {"Name": "RelayCube", "Map": "/Game/Maps/RelayStart", "EngineRoot": str(engine),
                  "ReportDir": str(work / "lookup")}
        (work / "lookup-request.json").write_text(json.dumps(params), encoding="utf-8")
        batch = r"""@echo off
cd /d "%~dp0"
set "LOCALAPPDATA=%CD%\profile"
set "APPDATA=%CD%\roaming"
set "TEMP=%CD%\scratch"
set "TMP=%TEMP%"
set "PYTHONUTF8=1"
set "PSModulePath=%SYSTEMROOT%\System32\WindowsPowerShell\v1.0\Modules"
set "UE-LocalDataCachePath=%CD%\ddc"
set "UE-CmdLineArgs=-DDC=(InstalledEnginePak,Local) -UserDir="%CD%\profile" -NoZenAutoLaunch -RenderOffscreen"
set "PATH=%SYSTEMROOT%\System32;%SYSTEMROOT%\System32\WindowsPowerShell\v1.0;%SYSTEMROOT%"
set "PY=%CD%\profile\PlayableRelay\runtimes\python-VERSION\python.exe"
"%PY%" -I probe.py network sandbox > isolation.json 2> network.err
if errorlevel 1 exit /b 21
"%PY%" -I check_runtime.py > tool.log 2>&1
if errorlevel 1 exit /b 22
"%PY%" -I probe.py editor > mcp.log 2>&1
exit /b %errorlevel%
"""
        (work / "qa.cmd").write_text(batch.replace("python-VERSION", "python-" + tool["version"]), encoding="ascii")
        report["stage"] = "network-and-editor"
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            peers = {"local": listener.getsockname(), "external": (socket.gethostbyname("www.python.org"), 443)}
            (work / "peers.json").write_text(json.dumps(peers), encoding="ascii")
            report["hostControl"] = json.loads(subprocess.check_output(
                [str(python), "-I", "probe.py", "network", "host"], cwd=work, text=True))
            run([launcher, "run", profile, work], host)
        report["isolation"] = read(work / "isolation.json")
        report["toolPython"] = (work / "tool.log").read_text().strip()
        result, = list((work / "lookup").glob("*/result.json"))
        data = read(result)
        actor, = data["matches"]
        log = result.with_name("editor.log")
        output = log.read_text(encoding="utf-8-sig", errors="replace")
        python_version = re.search(r"LogPython: Using Python (3\.11\.\d+)", output)
        if (f'python={tool["version"]}' not in report["toolPython"]
                or "PLAYABLERELAY_OBJECT_LOOKUP_OK" not in output or not python_version
                or data["status"] != "found" or actor["label"] != "RelayCube" or data["map"] != params["Map"]
                or actor["positionCm"] != [0, 65, 65] or "/Game/RelayEdits/CubeColor.CubeColor" not in actor["materials"]):
            raise ValueError("Released editor script did not recover the accepted map and tuned properties")
        report.update(status="passed", stage="complete", action="project.find_object", engine=accepted["engine"],
                      editorPython=python_version[1], runId=result.parent.name, resultSha256=digest(result),
                      editorLogSha256=digest(log), map=data["map"], actor=actor)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        report.update(errorCode="offline_sandbox_failed", detail=str(exc),
                      recovery="Inspect the reported stage, network control, mcp.log and lookup editor.log.")
    finally:
        if profile and subprocess.run([str(launcher), "remove", profile], cwd=host).returncode:
            report.update(status="failed", errorCode="sandbox_cleanup_failed", detail=profile)
        (work / "sandbox-result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acceptance-directory", type=Path, required=True)
    parser.add_argument("--installer-directory", type=Path, required=True)
    parser.add_argument("--evidence-directory", type=Path, default=Path(os.environ["PUBLIC"]) / "Documents")
    args = parser.parse_args()
    sys.exit(verify(args.acceptance_directory.resolve(), args.installer_directory.resolve(),
                    args.evidence_directory.resolve()))
