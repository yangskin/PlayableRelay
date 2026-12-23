# Observable PIE scenarios

On `input_interrupted`, inspect `transition`. A new world and possessed pawn establish entry only. Check reset and the next interaction separately. Never resend an uncertain input.

For a missed interaction, compare inputSummary (events), motion.lastSample (observed target XYZ and yaw, camera yaw, game seconds), the intended target and actual game state. Check timing and route before editing gameplay. A missed turn alone cannot prove a blocked path. Inspect frames.json for intermediate positions.

Use project.development_status after interruption. Open the saved map with current modules. Verification checkpoints and starts fresh PIE. Use project.verify_gameplay with scenario "gate" for Design/Playtests/gate.json. Only use this when the game's own log exposes observable state. Otherwise capture media and report the specific evidence and gaps. Never change game rules to pass.

For active control compare a stable baseline with the expected response during actual input. Check handling, actor identity and direction. Camera motion, falling and path length alone cannot establish control. If media fails, keep same-run input and state evidence. Diagnose the visual gap separately before claiming visible feedback. If the first frame failed, verify whether any input ran.

For passive motion use `project.capture_gameplay` with `observe: {"actor":"@pawn"}` or an exact unique runtime name or label and optional `component`. No synthetic input is needed. For a deliberate level override supply `gameMode` as a class path. Compare object and camera separately in frames.json (centimeters, pitch/yaw/roll in degrees, game seconds, signed frame offset). Missing bindings, large offsets and changed instances cannot prove continuous motion. Check actual pixels separately.

Scenarios can add the same observation and optional `motion` limits (`minDistance`, `minAbsYaw`, `maxCameraDistance`, `maxAbsCameraYaw`). Distances are sampled path lengths and yaw is net unwrapped change. Choose a rate slow enough to avoid aliasing. A failed or uncertain operation can be looked up with `project.development_status` and its `operationId`. Inspect the report before any new attempt.

```json
{
  "map": "/Game/Maps/Courtyard", "category": "LogGarden",
  "duration": 6, "frameRate": 4, "profile": "normal",
  "initial": {"playing": true}, "always": {"assisted": false, "speed": 120},
  "steps": [{"moved": true}, {"checkpoint": "gate"}],
  "inputs": [{"at": 0, "key": "W", "event": "press"},
             {"at": 2, "key": "W", "event": "release"}]
}
```

The game emits a line beginning with `RelayState ` followed by a flat JSON object in that category on ready and on meaningful changes. Include live invariants in every sample. Use separate scenarios for distinct endings. Assert reset and the next interaction in order. Only for actual world replacement, set reloadKey on a capture or scenario. An in-place reset needs state evidence instead.

handled reports controller dispatch. A polled key can still take effect. worldTransition distinguishes untracked, observed world changes and explicit reload checks. Confirm the player's outcome with same-run state and frames. Never resend an uncertain input. Physical mouse movement needs separate proof.

- Use checks with entries like `{"blueprint":"/Game/Units/BP_Guard.BP_Guard","expect":{"Speed":120}}` and one entry per placed instance with instance instead of blueprint. Compare the live value in always. Inspect the game class and consumers separately.
- routes lists required checkpoint names observed during play. explore lists distinct alternative input arrays. Request route 1 through 8 for one alternative or "auto" to try them in order after a complete negative observation. Default 0. Missing visits do not prove a point is unreachable.
- Set profile to assisted for any debug help. This can never yield a normal pass. Do not infer unobserved rules from an assertion.
- baseline takes a prior default capture run ID on the same map. Compare first, middle and last frames at matching views. Brightness and contrast flags are prompts for review. Check shader warnings and HUD by eye.

Read the compact verdict first. Open the indicated receipt only for diagnostics, exact observations, visual review or handoff.
