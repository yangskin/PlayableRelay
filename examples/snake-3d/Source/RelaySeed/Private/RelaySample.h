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
    virtual void OnPossess(APawn* InPawn) override;
    void MoveForward();
    void MoveBack();
    void MoveLeft();
    void MoveRight();
    void MoveUp();
    void MoveDown();
    void RestartSample();
private:
    void Turn(const FIntVector& NewDirection);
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
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;

    // Head is element zero; coordinates are cells in the bounded 3D grid.
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FIntVector> SnakeCells;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FIntVector FoodCell;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FIntVector Direction;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 Score = 0;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bStarted = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bGameOver = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bWon = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 BoardHalfSize = 3;
    void RequestDirection(const FIntVector& NewDirection);
    void RestartSample();
private:
    void Advance();
    void PlaceFood();
    void RefreshPieces();
    void BuildFrame();
    AActor* MakeShape(const FVector& Position, const FVector& Scale, const FLinearColor& Color, bool bSphere = false);
    FVector CellPosition(const FIntVector& Cell) const;
    UPROPERTY() TArray<TObjectPtr<AActor>> Pieces;
    FIntVector PendingDirection;
    bool bTurnQueued = false;
    float StepElapsed = 0.f;
    int32 FoodIndex = 0;
};
