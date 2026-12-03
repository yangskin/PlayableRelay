#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/HUD.h"
#include "RelaySample.generated.h"

UCLASS()
class ARelaySampleController : public APlayerController
{
    GENERATED_BODY()
public:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;
    void Collect();
    void RestartSample();
    bool HasWon() const { return bWon; }
private:
    bool bWon = false;
    TWeakObjectPtr<AActor> Target;
};

UCLASS()
class ARelaySampleHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

UCLASS()
class ARelaySampleGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ARelaySampleGameMode();
};
