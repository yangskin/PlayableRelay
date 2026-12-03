#include "RelaySample.h"
#include "Components/InputComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "InputCoreTypes.h"

ARelaySampleGameMode::ARelaySampleGameMode()
{
    PlayerControllerClass = ARelaySampleController::StaticClass();
    HUDClass = ARelaySampleHUD::StaticClass();
}

void ARelaySampleController::BeginPlay()
{
    Super::BeginPlay();
    bShowMouseCursor = true;
    for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
    {
        if (It->GetActorNameOrLabel() == TEXT("RelayCube")) { Target = *It; break; }
    }
}

void ARelaySampleController::SetupInputComponent()
{
    Super::SetupInputComponent();
    InputComponent->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &ARelaySampleController::Collect);
    InputComponent->BindKey(EKeys::R, IE_Pressed, this, &ARelaySampleController::RestartSample);
}

void ARelaySampleController::Collect()
{
    if (bWon || !Target.IsValid()) return;
    FHitResult Hit;
    if (GetHitResultUnderCursor(ECC_Visibility, false, Hit) && Hit.GetActor() == Target.Get())
    {
        bWon = true;
        Target->SetActorHiddenInGame(true);
        Target->SetActorEnableCollision(false);
    }
}

void ARelaySampleController::RestartSample()
{
    if (!Target.IsValid()) return;
    bWon = false;
    Target->SetActorHiddenInGame(false);
    Target->SetActorEnableCollision(true);
}

void ARelaySampleHUD::DrawHUD()
{
    Super::DrawHUD();
    const ARelaySampleController* Player = Cast<ARelaySampleController>(GetOwningPlayerController());
    if (!Player || !Canvas || !GEngine) return;
    const FString Text = Player->HasWon()
        ? TEXT("Collected! You win. Press R to play again.")
        : TEXT("Find and click the cube to win. Press R to restart.");
    DrawText(Text, FLinearColor::White, 24.f, 24.f, GEngine->GetMediumFont(), 1.0f, false);
}
