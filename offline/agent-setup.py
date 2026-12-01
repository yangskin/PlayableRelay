"""Run the Windows setup action from this release using the Python standard library."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import sysconfig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--installer-directory", type=Path)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--engine-root", type=Path)
    parser.add_argument("--probe-runtime", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (sys.implementation.name != "cpython" or sys.version_info < (3, 11)
            or sysconfig.get_platform() != "win-amd64"):
        parser.exit(2, "Requires Windows x64 CPython 3.11 or later.\n")
    if args.probe_runtime:
        print("AGENT_PYTHON_OK " + sys.version.split()[0])
        return 0

    root = Path(__file__).resolve().parents[1]
    deploy = root / "scripts" / "deploy.ps1"
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = [str(powershell), "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", str(deploy), "setup", "-WithLocalService"]
    if args.offline:
        command.append("-Offline")
    if args.plan_only:
        command.append("-PlanOnly")
    for flag, value in (("-InstallerDirectory", args.installer_directory),
                        ("-EngineRoot", args.engine_root), ("-Project", args.project)):
        if value is not None:
            command.extend((flag, str(value.resolve())))
    # A host running PowerShell 7 may have incompatible modules first on PSModulePath.
    env = os.environ.copy()
    env["PSModulePath"] = str(powershell.parent / "Modules") + ";" + env.get("PSModulePath", "")
    print(f"AGENT_SETUP python={sys.version.split()[0]} action=setup", flush=True)
    return subprocess.run(command, env=env, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
