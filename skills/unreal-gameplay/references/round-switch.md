# A switch that locks for one round

Two players can reach a switch. The first valid request processed by the authority in a round wins. A held input, a reentrant listener and a competing player must never grant a second activation. A delayed callback from a prior round must never win the next round.

The server's game-thread handler derives the player ID from the authenticated requester, verifies the current phase, target, range and interaction permissions, and calls `TryActivate` with the round captured when the interaction began. A delayed task must keep that original round. Reading the current round at callback time would accept stale input. Only the rules owner calls `BeginRound`.

This is a value object for an actor or component. It needs `CoreMinimal.h` and has no world, UI or replication dependency. The round counter starts at one, increases monotonically and is scoped to one match. Discard old work and the object itself when the match ends.

```cpp
class FRoundSwitch
{
public:
    enum class EResult : uint8 { Activated, InvalidPlayer, WrongRound, Locked };

    EResult TryActivate(uint64 RequestedRound, const FGuid& PlayerId)
    {
        if (RequestedRound != Round) { return EResult::WrongRound; }
        if (!PlayerId.IsValid()) { return EResult::InvalidPlayer; }
        if (Winner.IsValid()) { return EResult::Locked; }

        Winner = PlayerId;
        return EResult::Activated;
    }

    bool BeginRound(uint64 NextRound)
    {
        if (NextRound <= Round) { return false; }
        Round = NextRound;
        Winner.Invalidate();
        return true;
    }

    uint64 GetRound() const { return Round; }
    FGuid GetWinner() const { return Winner; }

private:
    uint64 Round = 1;
    FGuid Winner;
};
```

On `Activated`, capture the committed round and winner by value, update the observable state and publish one notification. Keep a listener from starting the next round in the middle of publication. On a successful reset publish the new unlocked snapshot. A view that attaches later reads the current snapshot immediately. This example has no external grant or cost. If a reward can fail, settle that separately with a durable claim key and an explicit retry policy.

| Input in order | Result | Current winner |
| --- | --- | --- |
| Round 1, invalid ID | InvalidPlayer | none |
| Round 1, A | Activated | A |
| Round 1, A again, then B | Locked twice | A |
| Begin round 1 again | false | A |
| Begin round 2 | true | none |
| Begin round 1, then deliver B's old round 1 request | false, then WrongRound | none |
| Round 3 request before round 3 | WrongRound | none |
| Round 2, B | Activated | B |

For integration, hold the action across the reset, then release and press again. Check that the input binding captures a fresh round only on a new interaction. Re-possess the pawn and repeat to detect double subscriptions. In a networked session, check that a late observer sees B without replaying the activation effect. A unit test of the value object cannot establish these integration results.
