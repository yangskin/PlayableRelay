
#include "IPythonScriptPlugin.h"

TSharedPtr<FJsonObject> FRelayAssetAction::ExecuteInternal(const TSharedPtr<FJsonObject>& Params, FMCPEditorContext& Context)
{
    FString Id;
    FGuid Guid;
    if (!Params->TryGetStringField(TEXT("run_id"), Id) || !FGuid::ParseExact(Id, EGuidFormats::Digits, Guid))
        return CreateErrorResponse(TEXT("Invalid asset run identifier"));
    if (!GEditor || GEditor->PlayWorld)
        return CreateErrorResponse(TEXT("Stop PIE before inspecting or changing editor assets"));
    IPythonScriptPlugin* Python = IPythonScriptPlugin::Get();
    if (!Python || !Python->IsPythonAvailable())
        return CreateErrorResponse(TEXT("Editor Python is unavailable"));
    // Only the canonical GUID enters the fixed project-local dispatcher.
    const FString Script = FString::Printf(TEXT("import runpy, unreal; from pathlib import Path; runpy.run_path(str(Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())) / '.playablerelay/runtime/tools/ue_live_asset.py'))['execute']('%s')"), *Guid.ToString(EGuidFormats::Digits).ToLower());
    return Python->ExecPythonCommand(*Script) ? CreateSuccessResponse() : CreateErrorResponse(TEXT("Asset operation failed. Inspect the project log."));
}
