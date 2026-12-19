#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "RelaySample.generated.h"

class URelayStatusViewModel;
class UUserWidget;

UCLASS()
class ARelaySampleController : public APlayerController
{
    GENERATED_BODY()
public:
    ARelaySampleController();
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;
    void Collect();
    void RestartSample();
    bool HasWon() const { return bWon; }
    UUserWidget* GetStatusWidget() const { return StatusWidget; }
private:
    bool bWon = false;
    TWeakObjectPtr<AActor> Target;
    UPROPERTY()
    TSoftClassPtr<UUserWidget> StatusClass;
    UPROPERTY(Transient)
    TObjectPtr<UUserWidget> StatusWidget;
    UPROPERTY(Transient)
    TObjectPtr<URelayStatusViewModel> Status;
};

UCLASS()
class ARelaySampleGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ARelaySampleGameMode();
};
