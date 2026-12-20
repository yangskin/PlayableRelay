#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"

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
