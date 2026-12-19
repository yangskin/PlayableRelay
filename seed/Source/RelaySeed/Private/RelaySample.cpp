#include "RelaySample.h"
#include "Components/InputComponent.h"
#include "Blueprint/UserWidget.h"
#include "MVVMSubsystem.h"
#include "RelayStatusViewModel.h"
#include "View/MVVMView.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "InputCoreTypes.h"

ARelaySampleGameMode::ARelaySampleGameMode()
{
    PlayerControllerClass = ARelaySampleController::StaticClass();
}

ARelaySampleController::ARelaySampleController()
{
    // Defer loading until all MVVM modules and project redirects are ready.
    StatusClass = FSoftObjectPath(TEXT("/Game/UI/WBP_RelayStatus.WBP_RelayStatus_C"));
}

void ARelaySampleController::BeginPlay()
{
    Super::BeginPlay();
    bShowMouseCursor = true;
    for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
    {
        if (It->GetActorNameOrLabel() == TEXT("RelayCube")) { Target = *It; break; }
    }
    if (!IsLocalController()) return;
    UClass* Screen = StatusClass.LoadSynchronous();
    if (!Screen) return;
    StatusWidget = CreateWidget<UUserWidget>(this, Screen);
    if (!StatusWidget) return;
    StatusWidget->AddToPlayerScreen();
    if (UMVVMView* View = UMVVMSubsystem::GetViewFromUserWidget(StatusWidget))
    {
        const FName SourceName(TEXT("RelayStatusViewModel"));
        Status = Cast<URelayStatusViewModel>(View->GetViewModel(SourceName).GetObject());
        if (!Status)
        {
            auto* Instance = NewObject<URelayStatusViewModel>(StatusWidget);
            if (View->SetViewModel(SourceName, Instance)) Status = Instance;
        }
        if (Status) Status->SetCollected(HasWon());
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
        if (Status) Status->SetCollected(HasWon());
    }
}

void ARelaySampleController::RestartSample()
{
    if (!Target.IsValid()) return;
    bWon = false;
    Target->SetActorHiddenInGame(false);
    Target->SetActorEnableCollision(true);
    if (Status) Status->SetCollected(HasWon());
}
