## Choose ownership by lifetime

Pick one authoritative writer per fact. Use the existing class hierarchy. A small standalone mechanic may need just one actor with a few fields.

| Fact or responsibility | Usual home | Check |
| --- | --- | --- |
| Rules, spawn eligibility, phase transitions, win decision | GameMode or a server-side rules object | GameMode exists only on authority. Verify the active class and restart path. |
| Shared phase, score, clock deadline | GameState or a relevant replicated actor | Can a new observer reconstruct current play without old events? |
| Player identity, team or score that survives pawn replacement | PlayerState | Define the reset, travel and reconnect policy explicitly. |
| Player intent, possession and private interaction | PlayerController and current input component | Other clients cannot rely on having this controller. |
| Movement, damageable body, a world interaction | Pawn, Character, world actor or a reusable ActorComponent | Decide which state dies with the actor and which follows the player. |
| AI decision | Existing AIController, behavior tree or StateTree | Route AI actions through the same rule checks as player actions. Abort outstanding work on target loss. |
| World registry, per-player settings, session services | World, LocalPlayer or GameInstance subsystem, respectively | Match the scope. A GameInstance is local to its process and game instance. Keep world references out of longer-lived storage. |
| Progress across process restarts | Project save system or SaveGame | Store stable IDs and a schema version. Test load, migration and missing content. |
