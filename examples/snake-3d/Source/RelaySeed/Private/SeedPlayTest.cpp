#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
#include "Editor.h"
#include "RelaySample.h"
#include "InputCoreTypes.h"
#include "GameFramework/PlayerInput.h"
#include "Engine/World.h"
#include "ImageUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "HAL/PlatformTime.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"
#include "UnrealClient.h"

namespace
{
const TCHAR* Map = TEXT("/Game/Maps/RelayStart");

DEFINE_LATENT_AUTOMATION_COMMAND_ONE_PARAMETER(FCheckSnakePlay, FAutomationTestBase*, Test);
bool FCheckSnakePlay::Update()
{
    static int32 Stage = 0;
    static double Deadline = 0;
    UWorld* World = GEditor->PlayWorld;
    ARelaySampleController* Player = World ? Cast<ARelaySampleController>(World->GetFirstPlayerController()) : nullptr;
    ARelaySampleGameMode* Game = World ? World->GetAuthGameMode<ARelaySampleGameMode>() : nullptr;
    if (!Test->TestTrue(TEXT("Default map entered PIE with snake controller and game mode"), World && World->HasBegunPlay() && Player && Game &&
        UWorld::StripPIEPrefixFromPackageName(World->GetOutermost()->GetName(), World->StreamingLevelsPrefix) == Map))
    { Stage = 0; return true; }
    auto Key = [Player](FKey K) {
        Player->InputKey(FInputKeyParams(K, IE_Pressed, 1.0, false));
        Player->InputKey(FInputKeyParams(K, IE_Released, 0.0, false));
    };
    auto WaitFor = [&](bool bCondition) {
        if (bCondition) return true;
        if (FPlatformTime::Seconds() < Deadline) return false;
        Test->AddError(FString::Printf(TEXT("Timed out waiting for snake test stage %d"), Stage));
        Stage = 0;
        return true;
    };
    auto Next = [&]() { ++Stage; Deadline = FPlatformTime::Seconds() + 5.0; };
    if (Stage == 0) { Key(EKeys::R); Next(); return false; }
    if (Stage == 1)
    {
        if (!WaitFor(Game->SnakeCells.Num() == 3 && Game->Score == 0 && Game->SnakeCells[0] == FIntVector(0,0,0))) return false;
        if (Stage == 0) return true;
        Key(EKeys::S); Stage = 100; Deadline = FPlatformTime::Seconds() + 1.0; return false;
    }
    if (Stage == 100) { if (FPlatformTime::Seconds() < Deadline) return false; Test->TestTrue(TEXT("Reverse input does not start the game"), Game->Score == 0 && Game->SnakeCells[0] == FIntVector(0,0,0)); Test->AddInfo(TEXT("Reverse input rejected before start")); Key(EKeys::W); Stage = 2; Deadline = FPlatformTime::Seconds() + 5.0; return false; }
    if (Stage == 2)
    {
        if (!WaitFor(Game->Score >= 1)) return false;
        if (Stage == 0) return true;
        Test->TestTrue(TEXT("Reverse input rejected and first food grows snake"), Game->Direction == FIntVector(1,0,0) && Game->SnakeCells[0] == FIntVector(1,0,0) && Game->SnakeCells.Num() == 4 && Game->Score == 1);
        Test->AddInfo(TEXT("First food scored and snake grew"));
        FString Screenshot;
        if (FParse::Value(FCommandLine::Get(), TEXT("RelayScreenshot="), Screenshot))
        {
            FViewport* Viewport = GEditor->GetPIEViewport(); TArray<FColor> Pixels;
            if (Test->TestTrue(TEXT("Read rendered 3D snake viewport"), Viewport && GetViewportScreenShot(Viewport, Pixels)))
            {
                const FIntPoint Size = Viewport->GetSizeXY();
                if (Test->TestTrue(TEXT("Viewport has a rendered frame"), Size.X > 0 && Size.Y > 0 && Pixels.Num() == Size.X * Size.Y && Pixels.ContainsByPredicate([&Pixels](FColor C) { return C.R != Pixels[0].R || C.G != Pixels[0].G || C.B != Pixels[0].B; })))
                {
                    for (FColor& Pixel : Pixels) Pixel.A = 255;
                    Test->TestTrue(TEXT("Saved PIE screenshot"), FImageUtils::SaveImageByExtension(*Screenshot, FImageView(Pixels.GetData(), Size.X, Size.Y)));
                }
            }
        }
        Next(); return false;
    }
    if (Stage == 3)
    {
        if (!WaitFor(Game->Score >= 2)) return false;
        if (Stage == 0) return true;
        Key(EKeys::D); Next(); return false;
    }
    if (Stage == 4)
    {
        if (!WaitFor(Game->Score >= 3)) return false;
        if (Stage == 0) return true;
        Key(EKeys::S); Next(); return false;
    }
    if (Stage == 5)
    {
        if (!WaitFor(Game->Score >= 4)) return false;
        if (Stage == 0) return true;
        Key(EKeys::D); Next(); return false;
    }
    if (Stage == 6)
    {
        if (!WaitFor(Game->Score >= 5)) return false;
        if (Stage == 0) return true;
        Test->TestEqual(TEXT("Five food items increased length"), Game->SnakeCells.Num(), 8);
        Test->AddInfo(TEXT("Five food items scored and grew the snake"));
        Key(EKeys::W); Next(); return false;
    }
    if (Stage == 7)
    {
        if (!WaitFor(Game->SnakeCells[0] == FIntVector(2,2,0))) return false;
        if (Stage == 0) return true;
        Key(EKeys::A); Next(); return false;
    }
    if (Stage == 8)
    {
        if (!WaitFor(Game->bGameOver)) return false;
        if (Stage == 0) return true;
        Test->TestTrue(TEXT("Body collision leaves head inside board"), Game->SnakeCells[0] == FIntVector(2,2,0));
        Test->AddInfo(TEXT("Body collision ended the game"));
        Key(EKeys::R); Next(); return false;
    }
    if (Stage == 9)
    {
        if (!WaitFor(!Game->bGameOver && Game->Score == 0 && Game->SnakeCells[0] == FIntVector(0,0,0))) return false;
        if (Stage == 0) return true;
        Key(EKeys::Q); Next(); return false;
    }
    if (Stage == 10)
    {
        if (!WaitFor(Game->SnakeCells[0].Z == 1)) return false;
        if (Stage == 0) return true;
        Test->TestTrue(TEXT("Q moves in Z"), Game->Direction == FIntVector(0,0,1));
        Test->AddInfo(TEXT("Q input moved the snake on Z"));
        Key(EKeys::E); Next(); return false;
    }
    if (Stage == 11)
    {
        if (!WaitFor(Game->SnakeCells[0].Z == 2)) return false;
        if (Stage == 0) return true;
        Test->TestTrue(TEXT("Moving reverse input rejected"), Game->Direction == FIntVector(0,0,1));
        Test->AddInfo(TEXT("Moving reverse input was rejected"));
        Next(); return false;
    }
    if (Stage == 12)
    {
        if (!WaitFor(Game->bGameOver)) return false;
        if (Stage == 0) return true;
        Test->TestEqual(TEXT("Wall collision at upper boundary"), Game->SnakeCells[0].Z, Game->BoardHalfSize);
        Test->AddInfo(TEXT("Wall collision ended the game"));
        Key(EKeys::R); Next(); return false;
    }
    if (Stage == 13)
    {
        if (!WaitFor(!Game->bGameOver && Game->Score == 0 && Game->SnakeCells.Num() == 3 && Game->SnakeCells[0] == FIntVector(0,0,0))) return false;
        if (Stage == 0) return true;
        Test->TestTrue(TEXT("R restores initial direction and food"), Game->Direction == FIntVector(1,0,0) && Game->FoodCell == FIntVector(1,0,0));
        Test->AddInfo(TEXT("R restored the initial snake and food"));
        Key(EKeys::E); Next(); return false;
    }
    if (!WaitFor(Game->SnakeCells[0].Z == -1)) return false;
    if (Stage == 0) return true;
    Test->TestTrue(TEXT("E moves down in Z"), Game->Direction == FIntVector(0,0,-1));
    Test->AddInfo(TEXT("E input moved the snake down"));
    Stage = 0; return true;
}
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRelaySeedPlayTest, "PlayableRelay.Snake3D.Play", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FRelaySeedPlayTest::RunTest(const FString& Parameters)
{
    if (!AutomationOpenMap(Map)) return false;
    ADD_LATENT_AUTOMATION_COMMAND(FWaitLatentCommand(2.0f));
    ADD_LATENT_AUTOMATION_COMMAND(FCheckSnakePlay(this));
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    return true;
}
#endif
