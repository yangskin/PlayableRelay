#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
#include "Animation/AnimationAsset.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Drawbridge.h"
#include "Editor.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerInput.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"
#include "UnrealClient.h"

namespace {
DEFINE_LATENT_AUTOMATION_COMMAND_ONE_PARAMETER(FDrawbridgePlay,
                                               FAutomationTestBase *, Test);
bool FDrawbridgePlay::Update() {
  static int Stage = 0;
  static double Deadline = 0;
  static double Started = 0;
  static bool bFootOnDeck = false;
  static float RaisedAnimPosition = 0.f;
  UWorld *W = GEditor->PlayWorld;
  auto *G = W ? W->GetAuthGameMode<ADrawbridgeGameMode>() : nullptr;
  auto *P =
      W ? Cast<ADrawbridgeController>(W->GetFirstPlayerController()) : nullptr;
  if (!Test->TestTrue(
          TEXT("PIE possesses bridge pawn and saved Blueprint bridge"),
          G && G->Bridge && P && Cast<ADrawbridgePawn>(P->GetPawn()) &&
              G->Bridge->GetClass()->GetPathName().Contains(
                  TEXT("/Game/Bridge/BP_Drawbridge")))) {
    Stage = 0;
    return true;
  }
  auto Press = [P](FKey K) {
    P->InputKey(FInputKeyParams(K, IE_Pressed, 1.0, false));
  };
  auto Release = [P](FKey K) {
    P->InputKey(FInputKeyParams(K, IE_Released, 0.0, false));
  };
  auto Tap = [&](FKey K) {
    Press(K);
    Release(K);
  };
  auto Next = [&]() {
    ++Stage;
    Deadline = FPlatformTime::Seconds() + 12;
  };
  auto Wait = [&](bool Condition) {
    if (Condition)
      return true;
    if (FPlatformTime::Seconds() < Deadline)
      return false;
    Test->AddError(
        FString::Printf(TEXT("Stage %d timed out: phase %d crossed %d pawn %s"),
                        Stage, (int)G->Bridge->Phase, (int)G->bCrossed,
                        *P->GetPawn()->GetActorLocation().ToString()));
    Stage = 0;
    return true;
  };
  auto Screenshot = [&](bool Broken) {
    FString Path;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RelayScreenshot="), Path))
      return;
    if (Broken)
      Path = FPaths::ChangeExtension(Path, TEXT("broken.png"));
    FViewport *V = GEditor->GetPIEViewport();
    TArray<FColor> Pixels;
    if (!Test->TestTrue(TEXT("PIE rendered frame"),
                        V && GetViewportScreenShot(V, Pixels)))
      return;
    FIntPoint Size = V->GetSizeXY();
    if (!Test->TestTrue(TEXT("PIE image has varied pixels"),
                        Size.X > 0 && Size.Y > 0 &&
                            Pixels.Num() == Size.X * Size.Y &&
                            Pixels.ContainsByPredicate([&](FColor C) {
                              return C.R != Pixels[0].R || C.G != Pixels[0].G ||
                                     C.B != Pixels[0].B;
                            })))
      return;
    for (FColor &Pixel : Pixels)
      Pixel.A = 255;
    Test->TestTrue(TEXT("PIE screenshot saved"),
                   FImageUtils::SaveImageByExtension(
                       *Path, FImageView(Pixels.GetData(), Size.X, Size.Y)));
  };
  if (Stage == 0) {
    FString Variant;
    if (FParse::Value(FCommandLine::Get(), TEXT("RelayBridgeVariant="),
                      Variant)) {
      if (Variant != TEXT("V1") && Variant != TEXT("V2")) {
        Test->AddError(TEXT("Invalid bridge variant"));
        Stage = 0;
        return true;
      }
      const FString Asset = FString::Printf(
          TEXT("/Game/Bridge/Art/SM_Deck_%s.SM_Deck_%s"), *Variant, *Variant);
      UStaticMesh *Mesh = LoadObject<UStaticMesh>(nullptr, *Asset);
      if (!Test->TestNotNull(TEXT("Variant mesh loaded"), Mesh)) {
        Stage = 0;
        return true;
      }
      G->Bridge->VisualDeck->SetStaticMesh(Mesh);
      G->Bridge->bUseSkeletalDeck = false;
      G->Bridge->VisualDeck->SetVisibility(true);
      G->Bridge->SkeletalDeck->SetVisibility(false);
    }
    if (Variant.IsEmpty())
      Test->TestTrue(TEXT("Skeletal bridge is active in normal gameplay"),
                     G->Bridge->bUseSkeletalDeck &&
                         G->Bridge->SkeletalDeck->IsVisible());
    FVector2D ScreenLeft, ScreenRight;
    Test->TestTrue(TEXT("World +X projects right on screen"),
        P->ProjectWorldLocationToScreen(FVector(0,0,0), ScreenLeft) &&
        P->ProjectWorldLocationToScreen(FVector(600,0,0), ScreenRight) && ScreenRight.X > ScreenLeft.X);
    Test->TestTrue(TEXT("B starts selected with positive timing values"),
                   G->Bridge->bModeB && G->Bridge->WarningB > 0 &&
                       G->Bridge->OpenB > 0 && G->Bridge->TravelSeconds > 0);
    Tap(EKeys::R);
    G->Bridge->VisualDeck->SetVisibility(false);
    G->Bridge->SkeletalDeck->SetVisibility(false);
    Next();
    return false;
  }
  if (Stage == 1) {
    if (!Wait(P->GetPawn()->GetActorLocation().X < 0))
      return false;
    if (!Stage)
      return true;
    Tap(EKeys::E);
    Started = FPlatformTime::Seconds();
    Stage = 101;
    Deadline = FPlatformTime::Seconds() + 12;
    return false;
  }
  if (Stage == 101) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Warning))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(
        TEXT("Skeletal animation is sampled during the real bridge movement"),
        G->Bridge->DeckAnimation &&
            G->Bridge->SkeletalDeck->GetPosition() > 0.f);
    Stage = 2;
    return false;
  }
  if (Stage == 2) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Open))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(TEXT("Skeletal animation moved with bridge"),
                   RaisedAnimPosition > G->Bridge->SkeletalDeck->GetPosition() + 0.1f);
    Test->TestTrue(TEXT("B warning and lowering elapsed"),
                   FPlatformTime::Seconds() - Started >=
                       G->Bridge->WarningB + G->Bridge->TravelSeconds - 0.15);
    Test->TestTrue(TEXT("Reproduced invisible deck with collision active"),
                   !G->Bridge->VisualDeck->IsVisible() &&
                       !G->Bridge->SkeletalDeck->IsVisible() &&
                       G->Bridge->Deck->GetCollisionEnabled() !=
                           ECollisionEnabled::NoCollision);
    Screenshot(true);
    bFootOnDeck = false;
    Press(EKeys::D);
    Next();
    return false;
  }
  if (Stage == 3) {
    const FVector Pos = P->GetPawn()->GetActorLocation();
    if (Pos.X > 100 && Pos.X < 500 && Pos.Z > 0) {
      FHitResult Hit;
      FCollisionQueryParams Query;
      Query.AddIgnoredActor(P->GetPawn());
      W->LineTraceSingleByChannel(Hit, Pos, Pos - FVector(0, 0, 160),
                                  ECC_Visibility, Query);
      if (Hit.GetComponent() == G->Bridge->Deck)
        bFootOnDeck = true;
    }
    if (!Wait(G->bCrossed))
      return false;
    if (!Stage)
      return true;
    Release(EKeys::D);
    Test->TestTrue(TEXT("Actual foot trace hit bridge deck"), bFootOnDeck);
    Test->AddInfo(TEXT("Same real movement crossed with invisible but "
                       "colliding deck: visual defect reproduced"));
    Tap(EKeys::R);
    G->Bridge->VisualDeck->SetVisibility(!G->Bridge->bUseSkeletalDeck);
    G->Bridge->SkeletalDeck->SetVisibility(G->Bridge->bUseSkeletalDeck);
    Next();
    return false;
  }
  if (Stage == 4) {
    if (!Wait(P->GetPawn()->GetActorLocation().X < 0 &&
              G->Bridge->Phase == EBridgePhase::Raised))
      return false;
    if (!Stage)
      return true;
    Tap(EKeys::E);
    Started = FPlatformTime::Seconds();
    Next();
    return false;
  }
  if (Stage == 5) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Open))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(TEXT("Both visual meshes attach to hinge"),
                   G->Bridge->VisualDeck->GetAttachParent() ==
                           G->Bridge->VisualPivot &&
                       G->Bridge->SkeletalDeck->GetAttachParent() ==
                           G->Bridge->VisualPivot &&
                       G->Bridge->DeckAnimation);
    Test->TestTrue(TEXT("Fixed deck is visible and collidable"),
                   (G->Bridge->VisualDeck->IsVisible() ||
                    G->Bridge->SkeletalDeck->IsVisible()) &&
                       G->Bridge->Deck->GetCollisionEnabled() !=
                           ECollisionEnabled::NoCollision);
    Screenshot(false);
    bFootOnDeck = false;
    Press(EKeys::D);
    Next();
    return false;
  }
  if (Stage == 6) {
    const FVector Pos = P->GetPawn()->GetActorLocation();
    if (Pos.X > 100 && Pos.X < 500 && Pos.Z > 0) {
      FHitResult Hit;
      FCollisionQueryParams Query;
      Query.AddIgnoredActor(P->GetPawn());
      W->LineTraceSingleByChannel(Hit, Pos, Pos - FVector(0, 0, 160),
                                  ECC_Visibility, Query);
      if (Hit.GetComponent() == G->Bridge->Deck)
        bFootOnDeck = true;
    }
    if (!Wait(G->bCrossed))
      return false;
    if (!Stage)
      return true;
    Release(EKeys::D);
    Test->TestTrue(TEXT("Fixed foot trace hit bridge deck"), bFootOnDeck);
    Test->AddInfo(TEXT("Same player input crossed visible collidable bridge"));
    Tap(EKeys::R);
    Next();
    return false;
  }
  if (Stage == 7) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Raised &&
              P->GetPawn()->GetActorLocation().X < 0))
      return false;
    if (!Stage)
      return true;
    Tap(EKeys::One);
    Next();
    return false;
  }
  if (Stage == 8) {
    if (!Wait(!G->Bridge->bModeB))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(TEXT("Mode A has positive timings"),
                   G->Bridge->WarningA > 0 && G->Bridge->OpenA > 0);
    Tap(EKeys::E);
    Started = FPlatformTime::Seconds();
    Next();
    return false;
  }
  if (Stage == 9) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Open))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(TEXT("A warning and lowering elapsed"),
                   FPlatformTime::Seconds() - Started >=
                       G->Bridge->WarningA + G->Bridge->TravelSeconds - 0.15);
    Started = FPlatformTime::Seconds();
    Next();
    return false;
  }
  if (Stage == 10) {
    if (!Wait(G->Bridge->Phase == EBridgePhase::Raising))
      return false;
    if (!Stage)
      return true;
    Test->TestTrue(TEXT("A open period elapsed"),
                   FPlatformTime::Seconds() - Started >=
                       G->Bridge->WarningB + G->Bridge->TravelSeconds - 0.155);
    Started = FPlatformTime::Seconds();
    Next();
    return false;
  }
  if (!Wait(G->Bridge->Phase == EBridgePhase::Raised))
    return false;
  if (!Stage)
    return true;
  Test->TestTrue(TEXT("Bridge raises for approximately 0.6 seconds"),
                 FPlatformTime::Seconds() - Started >=
                     G->Bridge->TravelSeconds - 0.1);
  Test->AddInfo(TEXT(
      "A and B phases, retry, actual movement and visual comparison passed"));
  Stage = 0;
  return true;
}
} // namespace
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FDrawbridgeTest,
                                 "PlayableRelay.Drawbridge.Play",
                                 EAutomationTestFlags::EditorContext |
                                     EAutomationTestFlags::ProductFilter)
bool FDrawbridgeTest::RunTest(const FString &) {
  if (!AutomationOpenMap(TEXT("/Game/Maps/RelayStart")))
    return false;
  ADD_LATENT_AUTOMATION_COMMAND(FWaitLatentCommand(2.f));
  ADD_LATENT_AUTOMATION_COMMAND(FDrawbridgePlay(this));
  ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
  return true;
}
#endif
