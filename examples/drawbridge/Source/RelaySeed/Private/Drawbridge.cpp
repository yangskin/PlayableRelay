#include "Drawbridge.h"
#include "Animation/AnimationAsset.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerInput.h"
#include "HAL/FileManager.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogDrawbridge, Log, All);

namespace {
UStaticMesh *Cube() {
  return LoadObject<UStaticMesh>(nullptr,
                                 TEXT("/Engine/BasicShapes/Cube.Cube"));
}
} // namespace

ADrawbridgeActor::ADrawbridgeActor() {
  PrimaryActorTick.bCanEverTick = true;
  VisualPivot = CreateDefaultSubobject<USceneComponent>(TEXT("VisualPivot"));
  RootComponent = VisualPivot;
  Deck = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Deck"));
  Deck->SetupAttachment(VisualPivot);
  Deck->SetStaticMesh(Cube());
  Deck->SetRelativeLocation(FVector(300, 0, -15));
  Deck->SetRelativeScale3D(FVector(6, 2, 0.3f));
  Deck->SetCollisionProfileName(TEXT("BlockAll"));
  Deck->SetHiddenInGame(true);
  VisualDeck = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualDeck"));
  VisualDeck->SetupAttachment(VisualPivot);
  static ConstructorHelpers::FObjectFinder<UStaticMesh> Art(
      TEXT("/Game/Bridge/Art/SM_Deck.SM_Deck"));
  if (Art.Succeeded())
    VisualDeck->SetStaticMesh(Art.Object);
  VisualDeck->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  SkeletalDeck =
      CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("SkeletalDeck"));
  SkeletalDeck->SetupAttachment(VisualPivot);
  static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkeletalArt(
      TEXT("/Game/Bridge/Art/SK_Deck.SK_Deck"));
  if (SkeletalArt.Succeeded())
    SkeletalDeck->SetSkeletalMesh(SkeletalArt.Object);
  SkeletalDeck->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  SkeletalDeck->SetVisibility(false);
  static ConstructorHelpers::FObjectFinder<UAnimationAsset> Motion(
      TEXT("/Game/Bridge/Art/AN_Deck.AN_Deck"));
  if (Motion.Succeeded())
    DeckAnimation = Motion.Object;
  if (DeckAnimation)
    SkeletalDeck->SetAnimation(DeckAnimation);
}
void ADrawbridgeActor::BeginPlay() {
  Super::BeginPlay();
  if (DeckAnimation) {
    SkeletalDeck->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    SkeletalDeck->PlayAnimation(DeckAnimation, false);
    SkeletalDeck->SetPlayRate(0.f);
    UpdateVisualPose();
  }
}
void ADrawbridgeActor::OnConstruction(const FTransform &Transform) {
  Super::OnConstruction(Transform);
  VisualDeck->SetVisibility(!bUseSkeletalDeck);
  SkeletalDeck->SetVisibility(bUseSkeletalDeck);
  UpdateVisualPose();
}
void ADrawbridgeActor::UpdateVisualPose() {
  if (!SkeletalDeck || !VisualPivot || !DeckAnimation)
    return;
  const float Angle = VisualPivot->GetRelativeRotation().Pitch;
  SkeletalDeck->SetRelativeRotation(FRotator(-Angle, 0, 0));
  const float Raised = FMath::Clamp(-Angle / 45.f, 0.f, 1.f);
  SkeletalDeck->SetPosition(0.5f * DeckAnimation->GetPlayLength() * Raised,
                            false);
}
void ADrawbridgeActor::Trigger() {
  if (Phase == EBridgePhase::Raised) {
    Phase = EBridgePhase::Warning;
    UE_LOG(LogDrawbridge, Display, TEXT("phase=warning"));
    PhaseTime = 0;
  }
}
void ADrawbridgeActor::SelectMode(bool bUseB) {
  if (Phase == EBridgePhase::Raised)
    bModeB = bUseB;
}
void ADrawbridgeActor::ResetBridge() {
  Phase = EBridgePhase::Raised;
  PhaseTime = 0;
  VisualPivot->SetRelativeRotation(FRotator(-45, 0, 0));
  UpdateVisualPose();
}
void ADrawbridgeActor::Tick(float Delta) {
  Super::Tick(Delta);
  if (Phase == EBridgePhase::Raised)
    return;
  PhaseTime += Delta;
  if (Phase == EBridgePhase::Warning &&
      PhaseTime >= (bModeB ? WarningB : WarningA)) {
    Phase = EBridgePhase::Lowering;
    UE_LOG(LogDrawbridge, Display, TEXT("phase=lowering"));
    PhaseTime = 0;
  } else if (Phase == EBridgePhase::Lowering) {
    float T = FMath::Clamp(PhaseTime / TravelSeconds, 0.f, 1.f);
    VisualPivot->SetRelativeRotation(
        FRotator(FMath::Lerp(-45.f, 0.f, T), 0, 0));
    if (T >= 1) {
      Phase = EBridgePhase::Open;
      UE_LOG(LogDrawbridge, Display, TEXT("phase=open"));
      PhaseTime = 0;
    }
  } else if (Phase == EBridgePhase::Open &&
             PhaseTime >= (bModeB ? OpenB : OpenA)) {
    Phase = EBridgePhase::Raising;
    PhaseTime = 0;
  } else if (Phase == EBridgePhase::Raising) {
    float T = FMath::Clamp(PhaseTime / TravelSeconds, 0.f, 1.f);
    VisualPivot->SetRelativeRotation(
        FRotator(FMath::Lerp(0.f, -45.f, T), 0, 0));
    if (T >= 1) {
      Phase = EBridgePhase::Raised;
      PhaseTime = 0;
    }
  }
  UpdateVisualPose();
}
ADrawbridgePawn::ADrawbridgePawn() {
  GetCapsuleComponent()->InitCapsuleSize(32, 60);
  GetCharacterMovement()->MaxWalkSpeed = 460;
  Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
  Camera->SetupAttachment(RootComponent);
  Camera->SetRelativeLocation(FVector(150, 1100, 700));
  Camera->SetRelativeRotation(FRotator(-25, -90, 0));
  Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
  Body->SetupAttachment(RootComponent);
  Body->SetStaticMesh(Cube());
  Body->SetRelativeScale3D(FVector(0.5f, 0.5f, 1.f));
  Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  bUseControllerRotationYaw = false;
}
void ADrawbridgePawn::BeginPlay() { Super::BeginPlay(); }
void ADrawbridgeController::SetupInputComponent() {
  Super::SetupInputComponent();
  InputComponent->BindAxis(TEXT("BridgeMove"), this,
                           &ADrawbridgeController::Move);
  InputComponent->BindKey(EKeys::E, IE_Pressed, this,
                          &ADrawbridgeController::TriggerBridge);
  InputComponent->BindKey(EKeys::R, IE_Pressed, this,
                          &ADrawbridgeController::Restart);
  InputComponent->BindKey(EKeys::One, IE_Pressed, this,
                          &ADrawbridgeController::ModeA);
  InputComponent->BindKey(EKeys::Two, IE_Pressed, this,
                          &ADrawbridgeController::ModeB);
}
void ADrawbridgeController::Move(float Value) {
  if (APawn *P = GetPawn())
    P->AddMovementInput(FVector(1, 0, 0), Value);
}
void ADrawbridgeController::TriggerBridge() {
  if (auto *G = GetWorld()->GetAuthGameMode<ADrawbridgeGameMode>())
    if (G->Bridge && GetPawn() &&
        FVector::Dist2D(GetPawn()->GetActorLocation(),
                        G->Bridge->GetActorLocation()) <= 250.f)
      G->Bridge->Trigger();
}
void ADrawbridgeController::Restart() {
  if (auto *G = GetWorld()->GetAuthGameMode<ADrawbridgeGameMode>())
    G->RestartRound();
}
void ADrawbridgeController::ModeA() {
  if (auto *G = GetWorld()->GetAuthGameMode<ADrawbridgeGameMode>())
    if (G->Bridge)
      G->Bridge->SelectMode(false);
}
void ADrawbridgeController::ModeB() {
  if (auto *G = GetWorld()->GetAuthGameMode<ADrawbridgeGameMode>())
    if (G->Bridge)
      G->Bridge->SelectMode(true);
}

ADrawbridgeGameMode::ADrawbridgeGameMode() {
  PrimaryActorTick.bCanEverTick = true;
  DefaultPawnClass = ADrawbridgePawn::StaticClass();
  PlayerControllerClass = ADrawbridgeController::StaticClass();
  HUDClass = ADrawbridgeHUD::StaticClass();
}
void ADrawbridgeGameMode::BeginPlay() {
  Super::BeginPlay();
  bReplay = FParse::Param(FCommandLine::Get(), TEXT("RelayBridgeReplay"));
  if (bReplay) {
    FString Base;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RelayBridgeEvidence="), Base))
      Base = FPaths::ProjectSavedDir() / TEXT("DrawbridgeReplay");
    ReplayDirectory = Base / FGuid::NewGuid().ToString(EGuidFormats::Digits);
    IFileManager::Get().MakeDirectory(*ReplayDirectory, true);
    UE_LOG(LogTemp, Display, TEXT("DRAWBRIDGE_REPLAY_EVIDENCE %s"),
           *ReplayDirectory);
  }
  for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It) {
    if (It->ActorHasTag(TEXT("DrawbridgeDisabledSeed")) ||
        It->GetActorNameOrLabel() == TEXT("Floor") ||
        It->GetActorNameOrLabel() == TEXT("RelayCube")) {
      It->SetActorHiddenInGame(true);
      It->SetActorEnableCollision(false);
    }
  }
  for (TActorIterator<ADrawbridgeActor> It(GetWorld()); It; ++It) {
    Bridge = *It;
    break;
  }
  if (!Bridge)
    Bridge = GetWorld()->SpawnActor<ADrawbridgeActor>(FVector(0, 0, 0),
                                                      FRotator::ZeroRotator);
  Bridge->ResetBridge();
  for (float X : {-250.f, 850.f}) {
    AStaticMeshActor *Ground = GetWorld()->SpawnActor<AStaticMeshActor>(
        FVector(X, 0, -30), FRotator::ZeroRotator);
    if (Ground) {
      auto *Mesh = Ground->GetStaticMeshComponent();
      Mesh->SetMobility(EComponentMobility::Movable);
      Mesh->SetStaticMesh(Cube());
      Ground->SetActorScale3D(FVector(5, 4, 0.6));
      Mesh->SetCollisionProfileName(TEXT("BlockAll"));
    }
  }
  RestartRound();
}
void ADrawbridgeGameMode::Tick(float Delta) {
  Super::Tick(Delta);
  APlayerController *PC = GetWorld()->GetFirstPlayerController();
  if (PC && PC->GetPawn()) {
    const FVector Pos = PC->GetPawn()->GetActorLocation();
    if (!bCrossed && Pos.X > 650 && Pos.Z > 0) {
      bCrossed = true;
      UE_LOG(LogDrawbridge, Display, TEXT("player=crossed x=%.1f z=%.1f"), Pos.X, Pos.Z);
    }
    if (Pos.Z < -150)
      bFell = true;
  }
  if (bReplay)
    AdvanceReplay(Delta);
}
void ADrawbridgeGameMode::AdvanceReplay(float DeltaSeconds) {
  ReplayElapsed += DeltaSeconds;
  ADrawbridgeController *PC =
      Cast<ADrawbridgeController>(GetWorld()->GetFirstPlayerController());
  auto Finish = [&](bool Success, const TCHAR *Reason) {
    const FString Json =
        FString::Printf(TEXT("{\"status\":\"%s\",\"reason\":\"%s\","
                             "\"footOnDeck\":%s,\"crossed\":%s}"),
                        Success ? TEXT("passed") : TEXT("failed"), Reason,
                        bReplayFootOnDeck ? TEXT("true") : TEXT("false"),
                        bCrossed ? TEXT("true") : TEXT("false"));
    FFileHelper::SaveStringToFile(Json,
                                  *(ReplayDirectory / TEXT("result.json")));
    UE_LOG(LogTemp, Display, TEXT("DRAWBRIDGE_REPLAY_RESULT %s"), *Json);
    bReplay = false;
    FPlatformMisc::RequestExitWithStatus(false, Success ? 0 : 1,
                                         TEXT("RelayBridgeReplay"));
  };
  if (ReplayElapsed > 30.f) {
    Finish(false, TEXT("timeout"));
    return;
  }
  if (!PC || !PC->GetPawn() || !Bridge)
    return;
  auto Press = [PC](FKey Key) {
    PC->InputKey(FInputKeyParams(Key, IE_Pressed, 1.0, false));
  };
  auto Release = [PC](FKey Key) {
    PC->InputKey(FInputKeyParams(Key, IE_Released, 0.0, false));
  };
  if (ReplayStage == 0) {
    Press(EKeys::R);
    Release(EKeys::R);
    ReplayStage = 1;
    return;
  }
  if (ReplayStage == 1 && PC->GetPawn()->GetActorLocation().X < 0) {
    Press(EKeys::E);
    Release(EKeys::E);
    ReplayStage = 2;
    return;
  }
  if (ReplayStage == 2 && Bridge->Phase == EBridgePhase::Open) {
    FScreenshotRequest::RequestScreenshot(
        ReplayDirectory / TEXT("bridge-open.png"), true, false);
    ReplayStage = 3;
    return;
  }
  if (ReplayStage == 3 && !FScreenshotRequest::IsScreenshotRequested()) {
    Press(EKeys::D);
    ReplayStage = 4;
    return;
  }
  if (ReplayStage == 4) {
    const FVector Pos = PC->GetPawn()->GetActorLocation();
    if (Pos.X > 100 && Pos.X < 500 && Pos.Z > 0) {
      FHitResult Hit;
      FCollisionQueryParams Query;
      Query.AddIgnoredActor(PC->GetPawn());
      GetWorld()->LineTraceSingleByChannel(Hit, Pos, Pos - FVector(0, 0, 160),
                                           ECC_Visibility, Query);
      if (Hit.GetComponent() == Bridge->Deck)
        bReplayFootOnDeck = true;
    }
    if (bFell) {
      Release(EKeys::D);
      Finish(false, TEXT("fell"));
      return;
    }
    if (bCrossed) {
      Release(EKeys::D);
      FScreenshotRequest::RequestScreenshot(
          ReplayDirectory / TEXT("crossed.png"), true, false);
      ReplayStage = 5;
      return;
    }
  }
  if (ReplayStage == 5 && !FScreenshotRequest::IsScreenshotRequested()) {
    const bool Images = IFileManager::Get().FileExists(
                            *(ReplayDirectory / TEXT("bridge-open.png"))) &&
                        IFileManager::Get().FileExists(
                            *(ReplayDirectory / TEXT("crossed.png")));
    Finish(bReplayFootOnDeck && Images,
           Images ? TEXT("completed") : TEXT("missing screenshot"));
  }
}
void ADrawbridgeGameMode::RestartRound() {
  bCrossed = false;
  bFell = false;
  if (Bridge)
    Bridge->ResetBridge();
  APlayerController *PC = GetWorld()->GetFirstPlayerController();
  if (PC && PC->GetPawn()) {
    PC->GetPawn()->SetActorLocation(FVector(-150, 0, 100), false, nullptr,
                                    ETeleportType::TeleportPhysics);
    if (auto *C = Cast<ACharacter>(PC->GetPawn()))
      C->GetCharacterMovement()->StopMovementImmediately();
  }
}
void ADrawbridgeHUD::DrawHUD() {
  Super::DrawHUD();
  auto *G = GetWorld()->GetAuthGameMode<ADrawbridgeGameMode>();
  if (!G || !G->Bridge || !GEngine)
    return;
  UFont *Font = GEngine->GetMediumFont();
  DrawText(TEXT("DRAWBRIDGE   E: lower   A/D or arrows: move   R: retry"),
           FLinearColor::White, 20, 20, Font);
  DrawText(FString::Printf(
               TEXT("1: A (%.2fs / %.2fs)   2: B (%.2fs / %.2fs)   Mode: %s"),
               G->Bridge->WarningA, G->Bridge->OpenA, G->Bridge->WarningB,
               G->Bridge->OpenB, G->Bridge->bModeB ? TEXT("B") : TEXT("A")),
           FLinearColor::White, 20, 48, Font);
  const TCHAR *Phase = TEXT("Raised");
  switch (G->Bridge->Phase) {
  case EBridgePhase::Warning:
    Phase = TEXT("WARNING");
    break;
  case EBridgePhase::Lowering:
    Phase = TEXT("Lowering");
    break;
  case EBridgePhase::Open:
    Phase = TEXT("OPEN - CROSS NOW");
    break;
  case EBridgePhase::Raising:
    Phase = TEXT("Raising");
    break;
  default:
    break;
  }
  DrawText(FString::Printf(TEXT("%s  %s"), Phase,
                           G->bCrossed ? TEXT("CROSSED!")
                           : G->bFell  ? TEXT("FELL - press R to retry")
                                       : TEXT("")),
           FLinearColor::Yellow, 20, 78, Font);
}
