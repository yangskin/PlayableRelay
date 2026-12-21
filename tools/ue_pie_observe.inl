#include "EngineUtils.h"
#include "Components/SceneComponent.h"
#include "GameFramework/MovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"

// Native transform and view queries can straddle a tick or a world change.
// Read one named target only. Never resolve an editor object or execute a property path.
static void RelayObservePIE(UWorld* World, const APlayerController* Player, const APawn* Avatar,
                            const TSharedPtr<FJsonObject>& Params, const TSharedPtr<FJsonObject>& Data)
{
    const TSharedPtr<FJsonObject>* Request = nullptr;
    if (!Params.IsValid() || !Params->TryGetObjectField(TEXT("observe"), Request))
        return;
    const TSharedPtr<FJsonObject> Pose = MakeShared<FJsonObject>();
    Data->SetObjectField(TEXT("pose"), Pose);
    auto Missing = [&](const TCHAR* Reason) { Pose->SetStringField(TEXT("issue"), Reason); };
    FString Name, ComponentName;
    if (!(*Request)->TryGetStringField(TEXT("actor"), Name) || Name.IsEmpty() || Name.Len() > 128 ||
        ((*Request)->HasField(TEXT("component")) &&
         (!(*Request)->TryGetStringField(TEXT("component"), ComponentName) || ComponentName.IsEmpty() || ComponentName.Len() > 128)))
        return Missing(TEXT("invalid_observation"));
    if (!IsValid(Player) || !Player->IsLocalController() || !IsValid(Avatar) || Avatar->GetWorld() != World)
        return Missing(TEXT("player_unavailable"));
    const AActor* Target = nullptr;
    if (Name == TEXT("@pawn"))
        Target = Avatar;
    else
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            const AActor* Candidate = *It;
            if (!IsValid(Candidate) || Candidate->GetWorld() != World ||
                (Candidate->GetName() != Name && Candidate->GetActorLabel(false) != Name))
                continue;
            if (Target)
                return Missing(TEXT("ambiguous_target"));
            Target = Candidate;
        }
    }
    if (!IsValid(Target))
        return Missing(TEXT("target_missing"));
    const USceneComponent* Scene = Target->GetRootComponent();
    if (!ComponentName.IsEmpty())
    {
        const UActorComponent* Selected = nullptr;
        for (const UActorComponent* Candidate : Target->GetComponents())
        {
            if (!IsValid(Candidate) || Candidate->GetName() != ComponentName)
                continue;
            if (Selected)
                return Missing(TEXT("ambiguous_component"));
            Selected = Candidate;
        }
        if (!Selected)
            return Missing(TEXT("component_missing"));
        Pose->SetStringField(TEXT("component"), Selected->GetPathName());
        if (const UMovementComponent* Movement = Cast<UMovementComponent>(Selected))
        {
            Scene = Movement->UpdatedComponent;
            if (!IsValid(Scene))
                return Missing(TEXT("unbound_component"));
            Pose->SetStringField(TEXT("binding"), Scene->GetPathName());
        }
        else
            Scene = Cast<USceneComponent>(Selected);
    }
    if (!IsValid(Scene) || Scene->GetWorld() != World || !Scene->IsRegistered())
        return Missing(TEXT("transform_unavailable"));
    // Weak references distinguish recreated objects even if UE recycles a name or slot.
    static TWeakObjectPtr<const UWorld> PreviousWorld;
    static TWeakObjectPtr<const APawn> PreviousPawn;
    static TWeakObjectPtr<const USceneComponent> PreviousScene;
    static uint32 Generation = 0;
    if (PreviousWorld.Get() != World || PreviousPawn.Get() != Avatar || PreviousScene.Get() != Scene)
        ++Generation;
    PreviousWorld = World;
    PreviousPawn = Avatar;
    PreviousScene = Scene;
    Pose->SetNumberField(TEXT("generation"), Generation);
    Pose->SetStringField(TEXT("actor"), Target->GetPathName());
    Pose->SetStringField(TEXT("target"), Scene->GetPathName());
    Pose->SetStringField(TEXT("pawn"), Avatar->GetPathName());
    auto Transform = [](FVector Location, FRotator Rotation)
    {
        TArray<TSharedPtr<FJsonValue>> Values;
        for (double Value : {Location.X, Location.Y, Location.Z, Rotation.Pitch, Rotation.Yaw, Rotation.Roll})
            Values.Add(MakeShared<FJsonValueNumber>(Value));
        return Values;
    };
    FVector Eye;
    FRotator View;
    Player->GetPlayerViewPoint(Eye, View);
    Pose->SetArrayField(TEXT("camera"), Transform(Eye, View));
    Pose->SetArrayField(TEXT("object"), Transform(Scene->GetComponentLocation(), Scene->GetComponentRotation()));
}
