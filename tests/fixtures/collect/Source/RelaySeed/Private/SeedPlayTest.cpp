#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

#include "Editor.h"
#include "Blueprint/UserWidget.h"
#include "Components/TextBlock.h"
#include "MVVMSubsystem.h"
#include "RelayStatusViewModel.h"
#include "View/MVVMView.h"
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
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SViewport.h"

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

    return true;
}

// The raw 3D viewport target omits UMG. Capture the composed PIE widget at each input stage.
bool SaveRelayFrame(UWorld* World, int32 Stage)
{
    FString Shot;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RelayScreenshot="), Shot)) return true;
    auto* Client = World->GetGameViewport();
    const TSharedPtr<SViewport> Viewport = Client ? Client->GetGameViewportWidget() : nullptr;
    TArray<FColor> Pixels;
    FIntVector Size(0, 0, 0);
    if (!Viewport || !FSlateApplication::Get().TakeScreenshot(Viewport.ToSharedRef(), Pixels, Size)
        || Size.X <= 0 || Size.Y <= 0 || Pixels.Num() != Size.X * Size.Y
        || !Pixels.ContainsByPredicate([&Pixels](FColor C) { return C.R != Pixels[0].R
                || C.G != Pixels[0].G || C.B != Pixels[0].B; }))
    {
        return false;
    }
    for (FColor& Pixel : Pixels) Pixel.A = 255;
    if (Stage != 0)
    {
        Shot = FPaths::GetPath(Shot) / (Stage == 1 ? TEXT("Collected.png") : TEXT("Reset.png"));
    }
    return FImageUtils::SaveImageByExtension(*Shot, FImageView(Pixels.GetData(), Size.X, Size.Y));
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
    UUserWidget* Status = Player->GetStatusWidget();
    UTextBlock* Label = Status ? Cast<UTextBlock>(Status->GetWidgetFromName(TEXT("StatusLabel"))) : nullptr;
    if (!Test->TestTrue(TEXT("Status WBP is in the player viewport"), Status && Status->IsInViewport() && Label))
    {
        Stage = 0;
        return true;
    }
    UMVVMView* View = UMVVMSubsystem::GetViewFromUserWidget(Status);
    const URelayStatusViewModel* Source = View
        ? Cast<URelayStatusViewModel>(View->GetViewModel(TEXT("RelayStatusViewModel")).GetObject()) : nullptr;
    if (!Test->TestTrue(TEXT("Status WBP has an initialized ViewModel"), Source != nullptr))
    {
        Stage = 0;
        return true;
    }
    const FText Expected = Stage == 1
        ? NSLOCTEXT("RelayStatus", "Collected", "Collected! You win. Press R to play again.")
        : NSLOCTEXT("RelayStatus", "Ready", "Find and click the cube to win. Press R to restart.");
    Test->TestTrue(FString::Printf(TEXT("ViewModel status at input stage %d"), Stage), Source->StatusText.EqualTo(Expected));
    Test->TestTrue(FString::Printf(TEXT("Widget status at input stage %d"), Stage), Label->GetText().EqualTo(Expected));
    Test->TestTrue(FString::Printf(TEXT("Save composed PIE frame at stage %d"), Stage), SaveRelayFrame(World, Stage));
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
