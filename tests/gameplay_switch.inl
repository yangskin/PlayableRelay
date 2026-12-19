// Included only in the disposable acceptance fixture after the installed example.
static bool CheckRoundSwitch(FAutomationTestBase& Test)
{
    using EResult = FRoundSwitch::EResult;
    const FGuid PlayerA(1, 0, 0, 0);
    const FGuid PlayerB(2, 0, 0, 0);
    FRoundSwitch Switch;
    bool bPassed = true;
    auto Check = [&Test, &bPassed](const TCHAR* Label, bool bValue)
    {
        Test.TestTrue(Label, bValue);
        bPassed &= bValue;
    };

    Check(TEXT("Round starts unlocked"), Switch.GetRound() == 1 && !Switch.GetWinner().IsValid());
    Check(TEXT("Invalid player rejected"), Switch.TryActivate(1, FGuid()) == EResult::InvalidPlayer);
    Check(TEXT("No side effects on rejection"), !Switch.GetWinner().IsValid());
    Check(TEXT("First claim accepted"), Switch.TryActivate(1, PlayerA) == EResult::Activated);
    Check(TEXT("Duplicate rejected"), Switch.TryActivate(1, PlayerA) == EResult::Locked);
    Check(TEXT("Competing claim rejected"), Switch.TryActivate(1, PlayerB) == EResult::Locked);
    Check(TEXT("Duplicate reset rejected"), !Switch.BeginRound(1));
    Check(TEXT("Winner preserved"), Switch.GetRound() == 1 && Switch.GetWinner() == PlayerA);
    Check(TEXT("Advance to next round"), Switch.BeginRound(2));
    Check(TEXT("Unlock on reset"), Switch.GetRound() == 2 && !Switch.GetWinner().IsValid());
    Check(TEXT("No rollback"), !Switch.BeginRound(1));
    Check(TEXT("Delayed claim rejected"), Switch.TryActivate(1, PlayerB) == EResult::WrongRound);
    Check(TEXT("Future claim rejected"), Switch.TryActivate(3, PlayerB) == EResult::WrongRound);
    Check(TEXT("Round still open"), Switch.GetRound() == 2 && !Switch.GetWinner().IsValid());
    Check(TEXT("Fresh claim accepted"), Switch.TryActivate(2, PlayerB) == EResult::Activated);
    Check(TEXT("New winner"), Switch.GetWinner() == PlayerB);
    if (bPassed)
    {
        UE_LOG(LogTemp, Display, TEXT("PLAYABLERELAY_GAMEPLAY_SWITCH_OK"));
    }
    return bPassed;
}
