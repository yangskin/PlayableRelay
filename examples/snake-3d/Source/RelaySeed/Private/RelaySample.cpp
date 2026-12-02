#include "RelaySample.h"
#include "Camera/CameraActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "InputCoreTypes.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
constexpr float CellSize = 110.f;
constexpr float StepSeconds = 0.65f;
const FVector BoardCenter(0.f, 0.f, 550.f);
}

ARelaySampleGameMode::ARelaySampleGameMode()
{
    PrimaryActorTick.bCanEverTick = true;
    PlayerControllerClass = ARelaySampleController::StaticClass();
    HUDClass = ARelaySampleHUD::StaticClass();
}

void ARelaySampleGameMode::BeginPlay()
{
    Super::BeginPlay();
    // Preserve the saved object for lookup and recovery; hide it only during play.
    for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
        if (It->GetActorNameOrLabel() == TEXT("RelayCube")) It->SetActorHiddenInGame(true);
    BuildFrame();
    RestartSample();
}

void ARelaySampleGameMode::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bStarted || bGameOver || bWon) return;
    StepElapsed += DeltaSeconds;
    if (StepElapsed >= StepSeconds)
    {
        StepElapsed -= StepSeconds;
        Advance();
    }
}

void ARelaySampleGameMode::RestartSample()
{
    SnakeCells = { FIntVector(0,0,0), FIntVector(-1,0,0), FIntVector(-2,0,0) };
    Direction = PendingDirection = FIntVector(1,0,0);
    Score = 0;
    bStarted = bGameOver = bWon = bTurnQueued = false;
    StepElapsed = 0.f;
    FoodIndex = 0;
    FoodCell = FIntVector(1,0,0);
    RefreshPieces();
}

void ARelaySampleGameMode::RequestDirection(const FIntVector& NewDirection)
{
    if (bGameOver || bWon || bTurnQueued || NewDirection == FIntVector(-Direction.X,-Direction.Y,-Direction.Z)) return;
    if (FMath::Abs(NewDirection.X) + FMath::Abs(NewDirection.Y) + FMath::Abs(NewDirection.Z) != 1) return;
    bStarted = true;
    if (NewDirection == Direction) return;
    PendingDirection = NewDirection;
    bTurnQueued = true;
}

void ARelaySampleGameMode::Advance()
{
    Direction = PendingDirection;
    bTurnQueued = false;
    const FIntVector Next = SnakeCells[0] + Direction;
    const bool bGrowing = Next == FoodCell;
    const bool bOutside = FMath::Abs(Next.X) > BoardHalfSize || FMath::Abs(Next.Y) > BoardHalfSize || FMath::Abs(Next.Z) > BoardHalfSize;
    // Moving into the old tail is legal when it will leave on this step.
    const int32 CollisionLength = SnakeCells.Num() - (bGrowing ? 0 : 1);
    bool bHitBody = false;
    for (int32 I = 0; I < CollisionLength; ++I) if (SnakeCells[I] == Next) { bHitBody = true; break; }
    if (bOutside || bHitBody) { bGameOver = true; return; }
    SnakeCells.Insert(Next, 0);
    if (bGrowing) { ++Score; PlaceFood(); }
    else SnakeCells.Pop();
    RefreshPieces();
}

void ARelaySampleGameMode::PlaceFood()
{
    static const FIntVector Opening[] = { FIntVector(2,0,0), FIntVector(2,1,0), FIntVector(1,1,0), FIntVector(1,2,0) };
    while (FoodIndex < UE_ARRAY_COUNT(Opening))
    {
        const FIntVector Candidate = Opening[FoodIndex++];
        if (!SnakeCells.Contains(Candidate)) { FoodCell = Candidate; return; }
    }
    for (int32 Z = -BoardHalfSize; Z <= BoardHalfSize; ++Z)
        for (int32 Y = -BoardHalfSize; Y <= BoardHalfSize; ++Y)
            for (int32 X = -BoardHalfSize; X <= BoardHalfSize; ++X)
            {
                const FIntVector Candidate(X,Y,Z);
                if (!SnakeCells.Contains(Candidate)) { FoodCell = Candidate; return; }
            }
    bWon = true;
}

FVector ARelaySampleGameMode::CellPosition(const FIntVector& Cell) const
{
    return BoardCenter + FVector(Cell.X, Cell.Y, Cell.Z) * CellSize;
}

AActor* ARelaySampleGameMode::MakeShape(const FVector& Position, const FVector& Scale, const FLinearColor& Color, bool bSphere)
{
    static UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    static UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    static UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
    AStaticMeshActor* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(Position, FRotator::ZeroRotator);
    if (!Actor) return nullptr;
    UStaticMeshComponent* Mesh = Actor->GetStaticMeshComponent();
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->SetStaticMesh(bSphere ? Sphere : Cube);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetCastShadow(false);
    Actor->SetActorScale3D(Scale);
    if (Base)
    {
        UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(Base, Actor);
        Material->SetVectorParameterValue(TEXT("Color"), Color);
        Mesh->SetMaterial(0, Material);
    }
    return Actor;
}

void ARelaySampleGameMode::RefreshPieces()
{
    for (AActor* Piece : Pieces) if (IsValid(Piece)) Piece->Destroy();
    Pieces.Reset();
    for (int32 I = 0; I < SnakeCells.Num(); ++I)
        Pieces.Add(MakeShape(CellPosition(SnakeCells[I]), FVector(I == 0 ? 0.86f : 0.70f), I == 0 ? FLinearColor(0.1f,0.9f,0.35f) : FLinearColor(0.04f,0.35f,0.15f)));
    if (!bWon) Pieces.Add(MakeShape(CellPosition(FoodCell), FVector(0.65f), FLinearColor(1.f,0.15f,0.05f), true));
}

void ARelaySampleGameMode::BuildFrame()
{
    const float Edge = (BoardHalfSize + 0.5f) * CellSize;
    const float LongScale = Edge * 2.f / 100.f;
    const FLinearColor Frame(0.15f,0.45f,0.8f);
    for (int32 A : {-1,1}) for (int32 B : {-1,1})
    {
        MakeShape(BoardCenter + FVector(0,A*Edge,B*Edge), FVector(LongScale,0.025f,0.025f), Frame);
        MakeShape(BoardCenter + FVector(A*Edge,0,B*Edge), FVector(0.025f,LongScale,0.025f), Frame);
        MakeShape(BoardCenter + FVector(A*Edge,B*Edge,0), FVector(0.025f,0.025f,LongScale), Frame);
    }
    // Grid on the bottom makes depth and cell spacing visible.
    for (int32 I = -BoardHalfSize; I <= BoardHalfSize; ++I)
    {
        const float Offset = I * CellSize;
        MakeShape(BoardCenter + FVector(Offset,0,-Edge), FVector(0.012f,LongScale,0.012f), Frame);
        MakeShape(BoardCenter + FVector(0,Offset,-Edge), FVector(LongScale,0.012f,0.012f), Frame);
    }
}

void ARelaySampleController::BeginPlay()
{
    Super::BeginPlay();
    bShowMouseCursor = false;
    bAutoManageActiveCameraTarget = false;
    ACameraActor* Camera = GetWorld()->SpawnActor<ACameraActor>(BoardCenter + FVector(-1000.f,-1250.f,1000.f), FRotator::ZeroRotator);
    if (Camera)
    {
        Camera->SetActorRotation((BoardCenter - Camera->GetActorLocation()).Rotation());
        SetViewTarget(Camera);
    }
}
void ARelaySampleController::OnPossess(APawn* InPawn)
{
    Super::OnPossess(InPawn);
    if (InPawn) { InPawn->SetActorHiddenInGame(true); InPawn->SetActorEnableCollision(false); }
}
void ARelaySampleController::SetupInputComponent()
{
    Super::SetupInputComponent();
    InputComponent->BindKey(EKeys::W, IE_Pressed, this, &ARelaySampleController::MoveForward);
    InputComponent->BindKey(EKeys::S, IE_Pressed, this, &ARelaySampleController::MoveBack);
    InputComponent->BindKey(EKeys::A, IE_Pressed, this, &ARelaySampleController::MoveLeft);
    InputComponent->BindKey(EKeys::D, IE_Pressed, this, &ARelaySampleController::MoveRight);
    InputComponent->BindKey(EKeys::Q, IE_Pressed, this, &ARelaySampleController::MoveUp);
    InputComponent->BindKey(EKeys::E, IE_Pressed, this, &ARelaySampleController::MoveDown);
    InputComponent->BindKey(EKeys::R, IE_Pressed, this, &ARelaySampleController::RestartSample);
}
void ARelaySampleController::Turn(const FIntVector& D) { if (auto* Game = GetWorld()->GetAuthGameMode<ARelaySampleGameMode>()) Game->RequestDirection(D); }
void ARelaySampleController::MoveForward() { Turn(FIntVector(1,0,0)); }
void ARelaySampleController::MoveBack() { Turn(FIntVector(-1,0,0)); }
void ARelaySampleController::MoveLeft() { Turn(FIntVector(0,-1,0)); }
void ARelaySampleController::MoveRight() { Turn(FIntVector(0,1,0)); }
void ARelaySampleController::MoveUp() { Turn(FIntVector(0,0,1)); }
void ARelaySampleController::MoveDown() { Turn(FIntVector(0,0,-1)); }
void ARelaySampleController::RestartSample() { if (auto* Game = GetWorld()->GetAuthGameMode<ARelaySampleGameMode>()) Game->RestartSample(); }

void ARelaySampleHUD::DrawHUD()
{
    Super::DrawHUD();
    const ARelaySampleGameMode* Game = GetWorld()->GetAuthGameMode<ARelaySampleGameMode>();
    if (!Game || !Canvas || !GEngine) return;
    UFont* Font = GEngine->GetMediumFont();
    DrawText(FString::Printf(TEXT("3D SNAKE   Score: %d   Length: %d"), Game->Score, Game->SnakeCells.Num()), FLinearColor::White, 24.f, 24.f, Font, 1.15f, false);
    DrawText(TEXT("W/S: X axis    A/D: Y axis    Q: up    E: down    R: restart"), FLinearColor::White, 24.f, 54.f, Font, 1.f, false);
    DrawText(TEXT("Eat the sphere. Avoid the frame and your body. No reversing."), FLinearColor::White, 24.f, 78.f, Font, 1.f, false);
    if (!Game->bStarted) DrawText(TEXT("Press W to start."), FLinearColor(1.f,0.8f,0.1f), 24.f, 112.f, Font, 1.3f, false);
    if (Game->bGameOver || Game->bWon)
        DrawText(Game->bWon ? TEXT("YOU WIN! Press R to play again.") : TEXT("GAME OVER - Press R to play again."), FLinearColor(1.f,0.8f,0.1f), 24.f, 112.f, Font, 1.3f, false);
}
