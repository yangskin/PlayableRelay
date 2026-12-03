"""Build a standalone Win64 game from a specific, committed Unreal project."""

import argparse
from hashlib import file_digest, sha256
import json
import mmap
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


def git(directory, *args):
    return subprocess.check_output(
        ["git", "-C", str(directory), *args], text=True, encoding="utf-8",
    ).strip()


def snapshot(project, revision, clone):
    project = project.resolve(strict=True)
    clone = clone.resolve()
    root = Path(git(project.parent, "rev-parse", "--show-toplevel")).resolve()
    commit = git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
    git(root, "clone", "--local", "--no-checkout", "--", str(root), str(clone))
    git(clone, "lfs", "install", "--local")
    git(clone, "lfs", "fetch", "origin", commit)
    git(clone, "checkout", "--detach", commit)
    git(clone, "lfs", "checkout")
    git(clone, "lfs", "fsck")
    descriptor = clone / project.relative_to(root)
    if not descriptor.is_file():
        raise ValueError(f"Selected revision {commit} does not contain {project.name}")
    return descriptor, commit


def run_uat(engine, project, archive, map_name, log):
    # Start the installed engine's AutomationTool with its bundled .NET host.
    # Passing an argv directly retains spaces and shell metacharacters in project paths.
    binaries = engine / "Engine/Binaries"
    hosts = sorted((binaries / "ThirdParty/DotNet").glob("*/win-x64/dotnet.exe"))
    automation = binaries / "DotNET/AutomationTool/AutomationTool.dll"
    if len(hosts) != 1 or not automation.is_file():
        raise ValueError("Expected UE 5.9 AutomationTool and one bundled x64 .NET host.")
    dotnet = hosts[0]
    env = os.environ.copy()
    env.update(DOTNET_ROOT=str(dotnet.parent), PATH=str(dotnet.parent) + os.pathsep + env["PATH"])
    # UBT writes the compiler argument into its response file for local and UBA builds.
    # Preserve both argv boundaries when UAT forwards the options to the UBT process.
    trim_source = subprocess.list2cmdline([f"/d1trimfile:{project.parent}{os.sep}"])
    ubt_options = subprocess.list2cmdline(["-PdbAltPath=%_PDB%", "-CompilerArguments=" + trim_source, "-WaitMutex"])
    args = [str(dotnet), str(automation), "-WaitForUATMutex", "BuildCookRun", f"-project={project}",
            "-platform=Win64", "-clientconfig=Development", "-build", "-cook", "-stage",
            "-pak", "-archive", f"-archivedirectory={archive}", "-prereqs", "-nodebuginfo",
            f"-ubtargs={ubt_options}", "-nop4", "-unattended", "-utf8output"]
    if map_name:
        args.append(f"-map={map_name}")
    # Cook loads the editor target even when the playable product uses the Game target.
    build_tool = binaries / "DotNET/UnrealBuildTool/UnrealBuildTool.dll"
    editors = list((project.parent / "Source").glob("*Editor.Target.cs"))
    if len(editors) > 1:
        raise ValueError("Multiple editor targets. Select an unambiguous project for cooking.")
    with log.open("wb") as output:
        if editors:
            target = editors[0].name.removesuffix(".Target.cs")
            subprocess.run([str(dotnet), str(build_tool), target, "Win64", "Development",
                            f"-Project={project}", "-WaitMutex", "-NoHotReloadFromIDE"],
                           cwd=build_tool.parent, env=env, stdout=output, stderr=subprocess.STDOUT, check=True)
            # UAT now builds just the Game target, so -WaitMutex reaches the UBT process.
            args.append("-skipbuildeditor")
        subprocess.run(args, cwd=automation.parent, env=env, stdout=output,
                       stderr=subprocess.STDOUT, check=True)


def checked_controls(project, relative):
    path = (project.parent / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(project.parent) or path.suffix.lower() != ".md":
        raise ValueError("Controls must be a project-relative Markdown file at the selected revision.")
    content = path.read_text(encoding="utf-8-sig")
    if not content.strip():
        raise ValueError(f"Empty player instructions: {relative}")
    return content


def check_project_debug_paths(binary, local_roots=()):
    # The MSVC RSDS record stores a GUID, an age, then the NUL-terminated PDB name.
    pattern = re.compile(rb"RSDS.{20}([^\x00]{1,4096}\.pdb)\x00", re.DOTALL | re.IGNORECASE)
    with binary.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for match in pattern.finditer(data):
            if b"/" in match[1] or b"\\" in match[1]:
                raise ValueError(f"{binary.name} contains a PDB directory. Rebuild with -PdbAltPath=%_PDB%.")
        # Source filenames can also appear outside a CodeView record (e.g. UE_LOG).
        prefixes = set()
        roots = {directory for root in (Path.home(), *local_roots)
                 for directory in (root.absolute(), root.resolve())}
        for root in roots:
            # TEMP may use an 8.3 name on Windows; the compiler can preserve either spelling.
            directory = root.as_posix().rstrip("/") + "/"
            for prefix in (directory, directory.replace("/", "\\")):
                for encoding in ("utf-8", "utf-16le"):
                    prefixes.add(prefix.encode(encoding).lower())
        # Search in blocks, retaining enough overlap for paths split by a block boundary.
        overlap = max(map(len, prefixes)) - 1
        tail = b""
        while block := data.read(4 * 1024 * 1024):
            window = tail + block.lower()
            if any(prefix in window for prefix in prefixes):
                raise ValueError(f"{binary.name} contains a local source directory. Check the compiler source-path settings and rebuild.")
            tail = window[-overlap:]


def write_delivery(folder, temporary_zip, controls, commit, engine_version, project_name, local_roots=()):
    launchers = list(folder.glob("*.exe"))
    if len(launchers) != 1 or not any(folder.rglob("*.pak")):
        raise ValueError("UAT archive is missing a unique Windows launcher or cooked pak.")
    files = {}
    with ZipFile(temporary_zip, "w", ZIP_DEFLATED, compresslevel=1) as bundle:
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(folder).as_posix()
            if name.startswith(project_name + "/Binaries/Win64/") and path.suffix.lower() == ".exe":
                check_project_debug_paths(path, local_roots)
            digest = sha256()
            with path.open("rb") as source, bundle.open(name, "w", force_zip64=True) as member:
                while block := source.read(1024 * 1024):
                    digest.update(block)
                    member.write(block)
            files[name] = digest.hexdigest()
        instructions = f"# Windows 试玩\n\n解压整个 ZIP，双击 `{launchers[0].name}`。\n\n{controls.strip()}\n\n"
        if "Engine/Extras/Redist/en-us/vc_redist.x64.exe" in files:
            script = "ue_playtest_prerequisites.ps1"
            data = Path(__file__).with_name(script).read_bytes()
            bundle.writestr(script, data)
            files[script] = sha256(data).hexdigest()
            instructions += ("遇到 VC++ x64 运行库提示时，让 Agent 在解压目录运行 "
                             "`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\ue_playtest_prerequisites.ps1 -Action ensure`。"
                             "该脚本使用包内的微软安装程序，完成后重新启动游戏。\n\n")
        instructions += f"反馈时请附版本 `{commit[:12]}`、按键顺序、看到的结果和希望改变的地方。\n"
        bundle.writestr("PLAYTEST.md", instructions)
        manifest = {"schema": 1, "project": project_name, "revision": commit, "engine": engine_version,
                    "platform": "Win64", "configuration": "Development", "launcher": launchers[0].name,
                    "files": files, "controlsSha256": sha256(instructions.encode()).hexdigest()}
        bundle.writestr("playtest-manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def package(args):
    project = args.project.resolve(strict=True)
    destination = args.destination.resolve()
    if destination.suffix.lower() != ".zip" or destination.exists():
        raise ValueError("Choose a new ZIP path. Existing playtest versions are preserved.")
    if args.map and not re.fullmatch(r"/Game/(?:\w+/)*\w+", args.map):
        raise ValueError("Expected a map package path such as /Game/Maps/RelayStart.")
    engine = args.engine.resolve(strict=True)
    version = json.loads((engine / "Engine/Build/Build.version").read_text("utf-8-sig"))
    if (version["MajorVersion"], version["MinorVersion"]) != (5, 9):
        raise ValueError("This release packages projects with UE 5.9.")
    engine_version = f'5.9.{version["PatchVersion"]}-{version["Changelist"]}'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, prefix=destination.stem + "-", suffix=".log", delete=False) as item:
        log = Path(item.name)
    print(f"PLAYTEST_BUILD_LOG {log}", flush=True)
    with TemporaryDirectory(prefix="RelayCook-") as scratch:
        temporary = Path(scratch)
        descriptor, commit = snapshot(project, args.revision, temporary / "src")
        association = json.loads(descriptor.read_text(encoding="utf-8-sig")).get("EngineAssociation")
        current_association = json.loads(project.read_text(encoding="utf-8-sig")).get("EngineAssociation")
        if association != current_association:
            raise ValueError("Selected revision uses a different engine association. Open that revision in its own checkout.")
        controls = checked_controls(descriptor, args.controls)
        run_uat(engine, descriptor, temporary / "archive", args.map, log)
        with NamedTemporaryFile(dir=destination.parent, suffix=".partial", delete=False) as partial:
            path = Path(partial.name)
        try:
            manifest = write_delivery(temporary / "archive/Windows", path, controls, commit,
                                      engine_version, project.stem, (temporary, project.parent))
            # On Windows rename fails if another build has already claimed the destination.
            path.rename(destination)
        finally:
            path.unlink(missing_ok=True)
    with destination.open("rb") as built:
        digest = file_digest(built, "sha256").hexdigest()
    print(json.dumps({"artifact": str(destination), "sha256": digest, "revision": commit,
                      "launcher": manifest["launcher"], "log": str(log)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--controls", default="Design/Gameplay.md")
    parser.add_argument("--map")
    try:
        package(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"PLAYTEST_BUILD_FAILED {exc}\n")
