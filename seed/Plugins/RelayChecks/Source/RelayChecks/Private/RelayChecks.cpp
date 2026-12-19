#include "RelayChecks.h"

IMPLEMENT_MODULE(FRelayChecksModule, RelayChecks)

#if WITH_DEV_AUTOMATION_TESTS
#include "Editor.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameMapsSettings.h"
#include "Framework/Application/SlateApplication.h"
#include "ImageUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"
#include "Widgets/SViewport.h"

namespace
{
DEFINE_LATENT_AUTOMATION_COMMAND_ONE_PARAMETER(FCheckRelayWorkspace, FAutomationTestBase*, Test);

bool FCheckRelayWorkspace::Update()
{
    UWorld* World = GEditor->PlayWorld;
    if (!Test->TestTrue(TEXT("PIE world started"), World && World->HasBegunPlay())) return true;
    Test->TestEqual(TEXT("PIE opened the configured game map"),
        UWorld::StripPIEPrefixFromPackageName(World->GetOutermost()->GetName(), World->StreamingLevelsPrefix),
        FPackageName::ObjectPathToPackageName(UGameMapsSettings::GetGameDefaultMap()));

    FString Path;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RelayScreenshot="), Path)) return true;
    auto* Client = World->GetGameViewport();
    TSharedPtr<SViewport> Viewport = Client ? Client->GetGameViewportWidget() : nullptr;
    TArray<FColor> Pixels;
    FIntVector Size(0, 0, 0);
    // An empty world legitimately renders a uniform frame.
    if (Test->TestTrue(TEXT("PIE viewport captured"), Viewport.IsValid() &&
        FSlateApplication::Get().TakeScreenshot(Viewport.ToSharedRef(), Pixels, Size) &&
        Size.X > 0 && Size.Y > 0 && Pixels.Num() == Size.X * Size.Y))
    {
        for (FColor& Pixel : Pixels) Pixel.A = 255;
        Test->TestTrue(TEXT("Saved PIE viewport"),
            FImageUtils::SaveImageByExtension(*Path, FImageView(Pixels.GetData(), Size.X, Size.Y)));
    }
    return true;
}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRelayWorkspacePlayTest, "PlayableRelay.Seed.Play",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FRelayWorkspacePlayTest::RunTest(const FString& Parameters)
{
    const FString Map = FPackageName::ObjectPathToPackageName(UGameMapsSettings::GetGameDefaultMap());
    if (!AutomationOpenMap(Map)) return false;
    ADD_LATENT_AUTOMATION_COMMAND(FWaitLatentCommand(2.0f));
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRelayWorkspace(this));
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    return true;
}
#endif
