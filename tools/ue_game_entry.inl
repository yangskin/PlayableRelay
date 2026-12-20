#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"
#include "FileHelpers.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"
#include "HAL/FileManager.h"

// SaveAsset cannot enumerate dirty maps and external packages or recheck the set
// in the same editor operation. No caller-supplied filesystem paths are accepted.
TSharedPtr<FJsonObject> FRelayCheckpointAction::ExecuteInternal(const TSharedPtr<FJsonObject>& Params, FMCPEditorContext& Context)
{
    const uint32 Pid = FPlatformProcess::GetCurrentProcessId();
    uint32 ExpectedPid = 0;
    FString Level;
    if (!GEditor || !IsInGameThread() || GEditor->PlayWorld || IsGarbageCollecting() || GIsSavingPackage ||
        !Params->TryGetNumberField(TEXT("expected_pid"), ExpectedPid) || Pid != ExpectedPid ||
        !Params->TryGetStringField(TEXT("map"), Level))
        return CreateErrorResponse(TEXT("Require a matching idle editor"));
    UWorld* World = GEditor->GetEditorWorldContext().World();
    if (!IsValid(World) || World->GetOutermost()->GetName() != Level)
        return CreateErrorResponse(TEXT("Editor map changed"));

    auto Dirty = []()
    {
        TArray<UPackage*> Maps, Content;
        UEditorLoadingAndSavingUtils::GetDirtyMapPackages(Maps);
        UEditorLoadingAndSavingUtils::GetDirtyContentPackages(Content);
        for (UPackage* Package : Content)
            Maps.AddUnique(Package);
        return Maps;
    };
    // Untitled levels have no destination for SavePackages. Allocate a fresh
    // recovery map only for a modified, unnamed editor world.
    bool bRecoveredMap = false;
    if (Level.StartsWith(TEXT("/Temp/Untitled")) && World->GetOutermost()->IsDirty())
    {
        Level = TEXT("/Game/Maps/L_Recovery_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
        if (FPackageName::DoesPackageExist(Level) ||
            !UEditorLoadingAndSavingUtils::SaveMap(World, Level) ||
            World->GetOutermost()->GetName() != Level || !FPackageName::DoesPackageExist(Level))
            return CreateErrorResponse(TEXT("Cannot persist the new level. Editor retained"));
        bRecoveredMap = true;
    }
    const TArray<UPackage*> Pending = Dirty();
    TArray<FString> Files;
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir());
    const FString Backup = FPaths::ProjectSavedDir() / TEXT("PlayableRelay/Development/Checkpoints") / FGuid::NewGuid().ToString(EGuidFormats::Digits);
    IFileManager& Manager = IFileManager::Get();
    for (UPackage* Package : Pending)
    {
        FString Filename;
        if (!IsValid(Package) || !Package->GetName().StartsWith(TEXT("/Game/")) ||
            Package->HasAnyPackageFlags(PKG_PlayInEditor) ||
            !FPackageName::TryConvertLongPackageNameToFilename(Package->GetName(), Filename,
                 Package->ContainsMap() ? FPackageName::GetMapPackageExtension() : FPackageName::GetAssetPackageExtension()))
            return CreateErrorResponse(TEXT("Cannot checkpoint a transient or non-project package"));
        Filename = FPaths::ConvertRelativePathToFull(Filename);
        if (!FPaths::IsUnderDirectory(Filename, Root))
            return CreateErrorResponse(TEXT("Package outside project content"));
        Files.Add(Filename);
        if (Manager.FileExists(*Filename))
        {
            const FString Copy = Backup / Filename.Mid(Root.Len());
            if (!Manager.MakeDirectory(*FPaths::GetPath(Copy), true) ||
                Manager.Copy(*Copy, *Filename, false) != COPY_OK)
                return CreateErrorResponse(TEXT("Could not preserve the previous file before saving"));
        }
    }
    if (Pending.Num() && !UEditorLoadingAndSavingUtils::SavePackages(Pending, true))
        return CreateErrorResponse(TEXT("Project save failed. Editor retained"));
    if (Dirty().Num() || GEditor->PlayWorld)
        return CreateErrorResponse(TEXT("Editor changed while saving"));
    for (const FString& File : Files)
        if (Manager.FileSize(*File) <= 0)
            return CreateErrorResponse(TEXT("Package file missing after save"));
    TSharedPtr<FJsonObject> Data = MakeShared<FJsonObject>();
    Data->SetNumberField(TEXT("pid"), Pid);
    Data->SetStringField(TEXT("map"), Level);
    Data->SetNumberField(TEXT("saved"), Pending.Num() + (bRecoveredMap ? 1 : 0));
    Data->SetBoolField(TEXT("clean"), true);
    if (Manager.DirectoryExists(*Backup))
        Data->SetStringField(TEXT("backup"), FPaths::ConvertRelativePathToFull(Backup));
    return CreateSuccessResponse(Data);
}

// One game-thread sample. Separate reflected object reads can span a level transition.
TSharedPtr<FJsonObject> FRelayPIERuntimeAction::ExecuteInternal(const TSharedPtr<FJsonObject>& Params, FMCPEditorContext& Context)
{
    if (!GEditor || !GEngine || !IsInGameThread())
        return CreateErrorResponse(TEXT("PIE observation requires the bound editor game thread"));
    UWorld* PlayWorld = nullptr;
    for (const FWorldContext& Candidate : GEngine->GetWorldContexts())
    {
        if (Candidate.WorldType != EWorldType::PIE || !IsValid(Candidate.World()))
            continue;
        if (PlayWorld)
            return CreateErrorResponse(TEXT("Ambiguous PIE worlds"));
        PlayWorld = Candidate.World();
    }
    if (!PlayWorld || PlayWorld != GEditor->PlayWorld)
        return CreateErrorResponse(TEXT("No unique active editor PIE world"));

    const AGameModeBase* Mode = PlayWorld->GetAuthGameMode();
    const APlayerController* Player = PlayWorld->GetFirstPlayerController();
    const APawn* Avatar = IsValid(Player) ? Player->GetPawn() : nullptr;
    auto ClassPath = [](const UObject* Value) -> FString
    {
        return IsValid(Value) ? Value->GetClass()->GetPathName() : FString();
    };
    TSharedPtr<FJsonObject> Data = MakeShared<FJsonObject>();
    Data->SetNumberField(TEXT("pid"), FPlatformProcess::GetCurrentProcessId());
    Data->SetStringField(TEXT("project"), FPaths::ConvertRelativePathToFull(FPaths::GetProjectFilePath()));
    Data->SetStringField(TEXT("world"), PlayWorld->GetPathName());
    Data->SetStringField(TEXT("package"), PlayWorld->GetOutermost()->GetName());
    Data->SetNumberField(TEXT("seconds"), PlayWorld->GetTimeSeconds());
    Data->SetBoolField(TEXT("begun"), PlayWorld->HasBegunPlay());
    Data->SetStringField(TEXT("gameMode"), ClassPath(Mode));
    Data->SetStringField(TEXT("controller"), ClassPath(Player));
    Data->SetBoolField(TEXT("local"), IsValid(Player) && Player->IsLocalController());
    Data->SetStringField(TEXT("pawn"), ClassPath(Avatar));
    Data->SetBoolField(TEXT("possessed"), IsValid(Avatar) && Avatar->GetController() == Player && Avatar->GetWorld() == PlayWorld);
    return CreateSuccessResponse(Data);
}
