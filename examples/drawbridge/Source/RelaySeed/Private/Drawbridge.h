#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Drawbridge.generated.h"

class UStaticMeshComponent;
class USkeletalMeshComponent;
class USceneComponent;
class UCameraComponent;
class UAnimationAsset;

UENUM(BlueprintType)
enum class EBridgePhase : uint8 { Raised, Warning, Lowering, Open, Raising };

UCLASS(Blueprintable)
class ADrawbridgeActor : public AActor {
  GENERATED_BODY()
public:
  ADrawbridgeActor();
  virtual void Tick(float DeltaSeconds) override;
  virtual void BeginPlay() override;
  virtual void OnConstruction(const FTransform &Transform) override;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<USceneComponent> VisualPivot;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<UStaticMeshComponent> Deck;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<UStaticMeshComponent> VisualDeck;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<USkeletalMeshComponent> SkeletalDeck;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Visual")
  bool bUseSkeletalDeck = true;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<UAnimationAsset> DeckAnimation;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Timing")
  float WarningA = 0.35f;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Timing")
  float OpenA = 1.6f;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Timing")
  float WarningB = 0.9f;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Timing")
  float OpenB = 3.f;
  UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Timing")
  float TravelSeconds = 0.6f;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  EBridgePhase Phase = EBridgePhase::Raised;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bModeB = true;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float PhaseTime = 0.f;
  void Trigger();
  void ResetBridge();
  void SelectMode(bool bUseB);
  void UpdateVisualPose();
};

UCLASS()
class ADrawbridgePawn : public ACharacter {
  GENERATED_BODY()
public:
  ADrawbridgePawn();
  virtual void BeginPlay() override;
  UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Camera;
  UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
};

UCLASS()
class ADrawbridgeController : public APlayerController {
  GENERATED_BODY()
public:
  virtual void SetupInputComponent() override;
  void Move(float Value);
  void TriggerBridge();
  void Restart();
  void ModeA();
  void ModeB();
};

UCLASS()
class ADrawbridgeHUD : public AHUD {
  GENERATED_BODY()
public:
  virtual void DrawHUD() override;
};

UCLASS()
class ADrawbridgeGameMode : public AGameModeBase {
  GENERATED_BODY()
public:
  ADrawbridgeGameMode();
  virtual void BeginPlay() override;
  virtual void Tick(float DeltaSeconds) override;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly)
  TObjectPtr<ADrawbridgeActor> Bridge;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bCrossed = false;
  UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bFell = false;
  void RestartRound();

private:
  void AdvanceReplay(float DeltaSeconds);
  bool bReplay = false;
  bool bReplayFootOnDeck = false;
  int32 ReplayStage = 0;
  float ReplayElapsed = 0.f;
  FString ReplayDirectory;
};
