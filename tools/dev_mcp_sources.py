"""Extract the pinned upstream MCP sources without MAX_PATH limitations."""
import json
import os
import shutil
import stat
import sys
import zipfile
from pathlib import PurePosixPath


def extended(path):
    path = os.path.abspath(path)
    if os.name == "nt" and not path.startswith("\\\\?\\"):
        return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path
    return path


def reject_link(path):
    if os.path.lexists(path):
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("reparse point in MCP source path: " + path)


def checked(root, parts):
    path = extended(root)
    reject_link(path)
    for part in parts:
        if not part or part in (".", "..") or part[-1:] in (".", " ") or any(c in part for c in '\\:*?"<>|'):
            raise ValueError("invalid archive path component: " + part)
        path = os.path.join(path, part)
        reject_link(path)
    return path


def extract(archive, destination, kind):
    roots = {"memory": ("servers/", "vendor/", "requirements.txt", "LICENSE"),
             "editor": ("Python/", "Source/", "UEEditorMCP.uplugin", "LICENSE")}[kind]
    count = 0
    with zipfile.ZipFile(extended(archive)) as z:
        top = None
        seen = set()
        for item in z.infolist():
            parts = PurePosixPath(item.filename).parts
            if not parts:
                continue
            if top is None:
                top = parts[0]
            if parts[0] != top or item.filename.startswith("/") or "\\" in item.filename or any(p in (".", "..") for p in parts):
                raise ValueError("unsafe or inconsistent archive path: " + item.filename)
            relative = "/".join(parts[1:])
            if not relative or not any(relative == r or relative.startswith(r) for r in roots):
                continue
            mode = item.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ValueError("archive symlink is not allowed: " + item.filename)
            path = checked(destination, parts[1:])
            key = path.casefold()
            if key in seen:
                raise ValueError("duplicate archive path: " + item.filename)
            seen.add(key)
            if item.is_dir():
                os.makedirs(path, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with z.open(item) as src, open(path, "xb") as dst:
                    shutil.copyfileobj(src, dst)
                count += 1
    if not count:
        raise ValueError("archive contained no selected files")
    print("MCP_SOURCE_EXTRACTED", kind, count)


def plugin(source, destination, revision):
    src = extended(source)
    dst = extended(destination)
    for relative in ("Source", "UEEditorMCP.uplugin", "LICENSE"):
        source_path = checked(src, [relative])
        target_path = checked(dst, [relative])
        if os.path.isdir(source_path):
            for base, dirs, files in os.walk(source_path, followlinks=False):
                reject_link(base)
                for name in dirs + files:
                    reject_link(os.path.join(base, name))
                target_base = checked(dst, [relative] + os.path.relpath(base, source_path).split(os.sep) if base != source_path else [relative])
                os.makedirs(target_base, exist_ok=True)
                for name in files:
                    with open(os.path.join(base, name), "rb") as a, open(checked(target_base, [name]), "xb") as b:
                        shutil.copyfileobj(a, b)
        else:
            with open(source_path, "rb") as a, open(target_path, "xb") as b:
                shutil.copyfileobj(a, b)
    changes = {
        "GraphActions.cpp": [("FMCPCommonUtils::FindPin(FuncNode, DefaultPair.Key, EGPD_Input)", "FMCPCommonUtils::FindPin(FuncNode, FString(*DefaultPair.Key), EGPD_Input)")],
        "MaterialActions.cpp": [("IsInvalidMaterialParameterName(Pair.Key)", "IsInvalidMaterialParameterName(FString(*Pair.Key))"), ("const FString& PropName = Pair.Key;", "const FString PropName(*Pair.Key);")],
        "NodeActions.cpp": [("const FString PinName = Pair.Key;", "const FString PinName(*Pair.Key);"), ("FindPin(MakeStructNode, Pair.Key, EGPD_Input)", "FindPin(MakeStructNode, FString(*Pair.Key), EGPD_Input)"), ("FindPin(AsyncNode, Pair.Key, EGPD_Input)", "FindPin(AsyncNode, FString(*Pair.Key), EGPD_Input)"), ("FindPin(NewNode, PinPair.Key, EGPD_Input)", "FindPin(NewNode, FString(*PinPair.Key), EGPD_Input)")],
    }
    for name, replacements in changes.items():
        path = checked(dst, ["Source", "UEEditorMCP", "Private", "Actions", name])
        with open(path, encoding="utf-8") as f:
            data = f.read()
        for old, new in replacements:
            if old not in data:
                raise ValueError("compatibility patch did not match: " + name)
            data = data.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(data)
    descriptor = checked(dst, ["UEEditorMCP.uplugin"])
    with open(descriptor, encoding="utf-8-sig") as f:
        data = json.load(f)
    data["EnabledByDefault"] = True
    with open(descriptor, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(checked(dst, [".playablerelay-revision"]), "x", encoding="utf-8") as f:
        f.write(revision)


if sys.argv[1] == "extract":
    extract(*sys.argv[2:])
elif sys.argv[1] == "plugin":
    plugin(*sys.argv[2:])
elif sys.argv[1] == "move":
    source, destination = map(extended, sys.argv[2:])
    reject_link(source)
    reject_link(destination)
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    os.rename(source, destination)
elif sys.argv[1] == "check":
    checked(sys.argv[2], sys.argv[3].split("/"))
else:
    raise ValueError("unknown operation")
