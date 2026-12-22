"""Extract the pinned upstream MCP sources without MAX_PATH limitations."""
import json
import hashlib
import tempfile
import time
from pathlib import Path
import uuid
import os
import shutil
import stat
import sys
import zipfile
from pathlib import PurePosixPath


LEGACY_EDITOR = '12f8327f3fb9efc54ab99758f80febd055ae4069:ue59-compat-1'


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


def rename_retry(source, destination):
    for delay in (0.1, 0.2, 0.4, 0.8, 1.6, None):
        try:
            os.rename(source, destination)
            return
        except PermissionError as error:
            if delay is None or getattr(error, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(delay)


def patch_endpoint(dst):
    # Bind port zero so Windows reserves a distinct port for each live editor.
    server = Path(checked(dst, ['Source', 'UEEditorMCP', 'Private', 'MCPServer.cpp']))
    source = server.read_text('utf-8-sig')
    anchor = 'bShouldStop = false;\n\tThread ='
    if source.count(anchor) != 1:
        raise ValueError('Unknown editor listener implementation.')
    source = source.replace('#include "MCPServer.h"', '#include "MCPServer.h"\n#include "Misc/FileHelper.h"\n#include "Misc/Paths.h"\n#include "HAL/FileManager.h"')
    code = '''if (FString(FPlatformProcess::ExecutableName(true)).Equals(TEXT("UnrealEditor"), ESearchCase::IgnoreCase))
    {
        const FString Endpoint = FPaths::ProjectDir() / TEXT(".playablerelay/mcp/editor-endpoint.json");
        const uint32 Pid = FPlatformProcess::GetCurrentProcessId();
        const FString Temp = Endpoint + FString::Printf(TEXT(".%u.tmp"), Pid);
        const FString Json = FString::Printf(TEXT("{\\"pid\\":%u,\\"port\\":%d}"), Pid, ListenerSocket->GetPortNo());
        if (!FFileHelper::SaveStringToFile(Json, *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
            || !IFileManager::Get().Move(*Endpoint, *Temp, true))
        {
            UE_LOG(LogMCP, Error, TEXT("Failed to register project MCP endpoint"));
            return false;
        }
    }
    '''
    source = source.replace('Port, MaxClients);', 'ListenerSocket->GetPortNo(), MaxClients);')
    server.write_bytes(source.replace(anchor, code + anchor).encode('utf-8'))
    bridge = Path(checked(dst, ['Source', 'UEEditorMCP', 'Private', 'MCPBridge.cpp']))
    source = bridge.read_text('utf-8-sig')
    if source.count('new FMCPServer(this, DefaultPort)') != 1:
        raise ValueError('Unknown editor bridge implementation.')
    bridge.write_bytes(source.replace('new FMCPServer(this, DefaultPort)', 'new FMCPServer(this, 0)')
                       .replace('Server started on port %d"), DefaultPort', 'Server started on an assigned port")').encode('utf-8'))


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
    if revision == LEGACY_EDITOR:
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
    if revision.endswith((':project-port-v1', ':project-port-v2', ':project-port-v3', ':project-port-v4')):
        patch_endpoint(dst)
        module = Path(dst) / 'Source/UEEditorMCP'
        rules = module / 'UEEditorMCP.Build.cs'
        rules.write_bytes(rules.read_bytes().replace(b'"UnrealEd",', b'"UnrealEd", "PythonScriptPlugin",'))
        header = module / 'Public/Actions/ProjectIdentityAction.h'
        declaration = header.read_text('utf-8-sig').split('class FGetProjectIdentityAction', 1)[1]
        with header.open('a', encoding='utf-8') as stream:
            stream.write('\nclass FRelayAssetAction' + declaration.replace('get_project_identity', 'relay_asset_run'))
            if revision.endswith((':project-port-v2', ':project-port-v3', ':project-port-v4')):
                stream.write('\nclass FRelayPIERuntimeAction' + declaration.replace('get_project_identity','relay_pie_runtime'))
                stream.write('\nclass FRelayCheckpointAction' + declaration.replace('get_project_identity','relay_checkpoint_packages'))
        bridge = module / 'Private/MCPBridge.cpp'
        code = bridge.read_text('utf-8-sig')
        anchor = 'ActionHandlers.Add(TEXT("get_project_identity")'
        if revision.endswith((':project-port-v2', ':project-port-v3', ':project-port-v4')):
            code = code.replace(anchor, 'ActionHandlers.Add(TEXT("relay_pie_runtime"), MakeShared<FRelayPIERuntimeAction>());\n\t' + anchor)
            code = code.replace(anchor, 'ActionHandlers.Add(TEXT("relay_checkpoint_packages"), MakeShared<FRelayCheckpointAction>());\n\t' + anchor)
        if code.count(anchor) != 1:
            raise ValueError('Unknown native identity registration.')
        bridge.write_bytes(code.replace(anchor, 'ActionHandlers.Add(TEXT("relay_asset_run"), MakeShared<FRelayAssetAction>());\n\t' + anchor).encode())
        action = module / 'Private/Actions/ProjectIdentityAction.cpp'
        with action.open('a', encoding='utf-8') as stream:
            stream.write(Path(__file__).with_name('ue_live_asset.inl').read_text('utf-8'))
            if revision.endswith((':project-port-v2', ':project-port-v3', ':project-port-v4')):
                entry = Path(__file__).with_name('ue_game_entry.inl').read_text('utf-8')
                if revision.endswith((':project-port-v3', ':project-port-v4')):
                    stream.write('\n' + Path(__file__).with_name('ue_pie_observe.inl').read_text('utf-8'))
                    anchor = '    Data->SetBoolField(TEXT("possessed")'
                    if entry.count(anchor) != 1:
                        raise ValueError('Missing PIE sample anchor')
                    entry = entry.replace(anchor, '    RelayObservePIE(PlayWorld, Player, Avatar, Params, Data);\n' + anchor)
                    if revision.endswith(':project-port-v4'):
                        stream.write('\n' + Path(__file__).with_name('ue_pie_generation.inl').read_text('utf-8'))
                        entry = entry.replace(anchor, '    Data->SetStringField(TEXT("worldGeneration"), RelayPIEGeneration(PlayWorld));\n' + anchor)
                stream.write('\n' + entry)
    descriptor = checked(dst, ["UEEditorMCP.uplugin"])
    with open(descriptor, encoding="utf-8-sig") as f:
        data = json.load(f)
    if revision.endswith((':project-port-v1', ':project-port-v2', ':project-port-v3', ':project-port-v4')):
        data['Plugins'].append({'Name':'PythonScriptPlugin', 'Enabled':True})
    data["EnabledByDefault"] = True
    with open(descriptor, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(checked(dst, [".playablerelay-revision"]), "x", encoding="utf-8") as f:
        f.write(revision)



def runtime_manifest(root):
    root = extended(root)
    path = checked(root, ['release-manifest.json'])
    with open(path, 'rb') as stream:
        raw = stream.read()
    manifest = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(manifest.get('files'), dict) or not manifest['files']:
        raise ValueError('Invalid runtime manifest')
    return root, raw, manifest


def verify_runtime(candidate, reference):
    candidate_root, candidate_raw, candidate_manifest = runtime_manifest(candidate)
    reference_root, reference_raw, reference_manifest = runtime_manifest(reference)
    if candidate_raw != reference_raw:
        raise ValueError('Project runtime differs from the selected release; use the managed update workflow.')
    for name, digest in candidate_manifest['files'].items():
        parts = name.split('/')
        file_path = checked(candidate_root, parts)
        with open(file_path, 'rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != digest:
            raise ValueError('Runtime file differs from its release manifest: ' + name)
    print('MCP_RUNTIME_VERIFIED', candidate_manifest.get('version', ''))


def copy_runtime(source, destination):
    source_root, raw, manifest = runtime_manifest(source)
    destination_root = extended(destination)
    reject_link(destination_root)
    os.makedirs(destination_root, exist_ok=False)
    for name, digest in manifest['files'].items():
        parts = name.split('/')
        src = checked(source_root, parts)
        dst = checked(destination_root, parts)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(src, 'rb') as input_file, open(dst, 'xb') as output_file:
            shutil.copyfileobj(input_file, output_file)
        with open(dst, 'rb') as output_file:
            if hashlib.file_digest(output_file, 'sha256').hexdigest() != digest:
                raise ValueError('Copied runtime file did not match manifest: ' + name)
    with open(checked(destination_root, ['release-manifest.json']), 'xb') as output_file:
        output_file.write(raw)
    verify_runtime(destination_root, source_root)


def managed_files(directory):
    """Exclude generated build products only at the root of a managed plugin."""
    root = extended(directory)
    result = {}
    for base, directories, files in os.walk(root, followlinks=False):
        reject_link(base)
        for name in directories + files:
            reject_link(os.path.join(base, name))
        if base == root:
            directories[:] = [d for d in directories if d not in ('Binaries','Intermediate','Saved','DerivedDataCache')]
        for name in files:
            path = os.path.join(base, name)
            with open(path,'rb') as stream:
                result[os.path.relpath(path,root)] = hashlib.file_digest(stream,'sha256').hexdigest()
    return result


def upgrade_legacy_plugin(previous_archive, current, prepared, backup_root, previous_revision=LEGACY_EDITOR,
                          expected_sha='f229dede7506d98a9eb66fe35daa0344999ba42ef7e390193857e22555e18257'):
    for path in (previous_archive, current, prepared, backup_root):
        reject_link(extended(path))
    with open(extended(previous_archive),'rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest() != expected_sha:
            raise ValueError('Previous plugin archive did not match the pinned release.')
    with tempfile.TemporaryDirectory(dir=extended(backup_root),prefix='compare-') as work:
        source, expected = os.path.join(work,'source'), os.path.join(work,'plugin')
        os.makedirs(source)
        os.makedirs(expected)
        extract(previous_archive, source, 'editor')
        plugin(source, expected, previous_revision)
        if managed_files(current) != managed_files(expected):
            raise ValueError('Managed plugin differs from the previous release. Preserve the project changes and reconcile the plugin before updating.')
    backup = checked(backup_root, ['previous-plugin-' + uuid.uuid4().hex])
    current = extended(current)
    rename_retry(current,backup)
    try:
        rename_retry(extended(prepared),current)
    except OSError:
        if not os.path.lexists(current):
            rename_retry(backup,current)
        raise
    print('MCP_PREVIOUS_PLUGIN_PRESERVED', backup)


if __name__ == '__main__':
    if sys.argv[1] == "extract":
        extract(*sys.argv[2:])
    elif sys.argv[1] == "plugin":
        plugin(*sys.argv[2:])
    elif sys.argv[1] == "runtime-copy":
        copy_runtime(*sys.argv[2:])
    elif sys.argv[1] == "runtime-verify":
        verify_runtime(*sys.argv[2:])
    elif sys.argv[1] == "upgrade-legacy":
        upgrade_legacy_plugin(*sys.argv[2:])
    elif sys.argv[1] == "move":
        source, destination = map(extended, sys.argv[2:])
        reject_link(source)
        reject_link(destination)
        if os.path.lexists(destination):
            raise FileExistsError(destination)
        rename_retry(source, destination)
    elif sys.argv[1] == "check":
        checked(sys.argv[2], sys.argv[3].split("/"))
    else:
        raise ValueError("unknown operation")
