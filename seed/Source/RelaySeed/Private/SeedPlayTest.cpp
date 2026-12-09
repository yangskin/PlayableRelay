#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

#include "Editor.h"
#include "RelaySample.h"
#include "InputCoreTypes.h"
#include "GameFramework/PlayerInput.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Components/StaticMeshComponent.h"
#include "ImageUtils.h"
#include "Misc/AutomationTest.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"
#include "UnrealClient.h"

namespace
{
const TCHAR* Map = TEXT("/Game/Maps/RelayStart");

DEFINE_LATENT_AUTOMATION_COMMAND_ONE_PARAMETER(FCheckRelayPlay, FAutomationTestBase*, Test);

bool FCheckRelayPlay::Update()
{
    UWorld* World = GEditor->PlayWorld;
    if (!Test->TestTrue(TEXT("Default map entered PIE"), World && World->HasBegunPlay() &&
        UWorld::StripPIEPrefixFromPackageName(World->GetOutermost()->GetName(), World->StreamingLevelsPrefix) == Map))
    {
        return true;
    }
    APlayerController* Player = World->GetFirstPlayerController();
    Test->TestTrue(TEXT("Player possesses a pawn"), Player && Player->GetPawn());
    AStaticMeshActor* Cube = nullptr;
    int32 Cubes = 0;
    for (TActorIterator<AStaticMeshActor> Actor(World); Actor; ++Actor)
    {
        if (Actor->GetActorLabel() == TEXT("RelayCube"))
        {
            ++Cubes;
            Cube = *Actor;
            const UStaticMeshComponent* Component = Actor->GetStaticMeshComponent();
            const UStaticMesh* Mesh = Component->GetStaticMesh();
            Test->TestTrue(TEXT("Play world uses the seed cube mesh"),
                Mesh && Mesh->GetPathName() == TEXT("/Engine/BasicShapes/Cube.Cube"));
            Test->TestTrue(TEXT("Cube visibility enabled in PIE"), !Actor->IsHidden() && Component->IsVisible());
        }
    }
    Test->TestEqual(TEXT("Exactly one RelayCube in play world"), Cubes, 1);

    FString Screenshot;
    if (FParse::Value(FCommandLine::Get(), TEXT("RelayScreenshot="), Screenshot))
    {
        FViewport* Viewport = GEditor->GetPIEViewport();
        TArray<FColor> Pixels;
        if (!Test->TestTrue(TEXT("Read pixels from the PIE viewport"), Viewport && GetViewportScreenShot(Viewport, Pixels)))
        {
            return true;
        }
        FIntPoint Size = Viewport->GetSizeXY();
        if (!Test->TestTrue(TEXT("Viewport has a rendered frame"), Size.X > 0 && Size.Y > 0 &&
            Pixels.Num() == Size.X * Size.Y && Pixels.ContainsByPredicate([&Pixels](FColor C) {
                return C.R != Pixels[0].R || C.G != Pixels[0].G || C.B != Pixels[0].B;
            })))
        {
            return true;
        }
        for (FColor& Pixel : Pixels) { Pixel.A = 255; }
        Test->TestTrue(TEXT("Saved PIE screenshot"),
            FImageUtils::SaveImageByExtension(*Screenshot, FImageView(Pixels.GetData(), Size.X, Size.Y)));
    }
    return true;
}

DEFINE_LATENT_AUTOMATION_COMMAND_ONE_PARAMETER(FCheckRelayInput, FAutomationTestBase*, Test);
bool FCheckRelayInput::Update()
{
    static int32 Stage = 0;
    UWorld* World = GEditor->PlayWorld;
    ARelaySampleController* Player = World ? Cast<ARelaySampleController>(World->GetFirstPlayerController()) : nullptr;
    AStaticMeshActor* Cube = nullptr;
    if (World) for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
        if (It->GetActorLabel() == TEXT("RelayCube")) { Cube = *It; break; }
    if (!Test->TestTrue(TEXT("Sample controller and cube available"), Player && Cube)) { Stage = 0; return true; }
    if (Stage == 0)
    {
        FVector2D Screen;
        if (!Test->TestTrue(TEXT("Cube projects to screen"), Player->ProjectWorldLocationToScreen(Cube->GetActorLocation(), Screen))) return true;
        Player->SetMouseLocation(FMath::RoundToInt(Screen.X), FMath::RoundToInt(Screen.Y));
        Player->InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, EKeys::LeftMouseButton, IE_Pressed, FPlatformTime::Cycles64()));
        Stage = 1;
        return false;
    }
    if (Stage == 1)
    {
        Test->TestTrue(TEXT("Click wins"), Player->HasWon() && Cube->IsHidden());
        Player->InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, EKeys::R, IE_Pressed, FPlatformTime::Cycles64()));
        Stage = 2;
        return false;
    }
    Test->TestTrue(TEXT("R restarts"), !Player->HasWon() && !Cube->IsHidden());
    Stage = 0;
    return true;
}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRelaySeedPlayTest, "PlayableRelay.Seed.Play",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FRelaySeedPlayTest::RunTest(const FString& Parameters)
{
    if (!AutomationOpenMap(Map)) { return false; }
    ADD_LATENT_AUTOMATION_COMMAND(FWaitLatentCommand(2.0f));
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRelayPlay(this));
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRelayInput(this));
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    return true;
}

#endif
