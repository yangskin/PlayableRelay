# UE 5.9 managed build recovery

## What the field run exposed

The previous Windows build had a normal Visual Studio discovery line containing `Error=False`. Its first displayed issue was a toolchain fault. The actual compiler action exited with 9666, UBA announced a retry without acceleration, and that attempt exited with 5. The next direct UBT invocation used `-NoUBA -MaxParallelActions=1`. A later direct compile overlapped a live editor. A file access denial on an object file cannot establish which process, if any, held it.

The C++ skill already named the managed build in both prompt versions. The shorter expert instructions left out the explicit warning against launching the editor directly. The session did not establish which files the model read. One run cannot attribute the bypass to a prompt change.

## What to do after a failure

1. Use the project-bound `project.build` action or its `relay.cmd build` client. Normal reuse of a verified current module keeps the existing editor. A build that invokes UBT follows the project checkpoint and shutdown path first.
2. Read the first issue and recovery. A source diagnostic points to a translation unit. A permission failure requires checking the named file and its owner. Exit code 5 alone does not identify the cause.
3. Only when the failed receipt offers `nextBuildMode=serial`, submit the same target once with `BuildMode=serial`. This runs a single local action at a time without UBA. An unsuccessful serial attempt cannot offer itself again. Do not change permissions, invent an environment change or invoke a separate build tool.
4. On interruption inspect `project.development_status` with the original `operationId`. Recent failed build records retain their first issue, recovery and log path even after another attempt replaces the latest receipt. Inspect any pending editor launch before further action.

## Acceptance boundary

A clean project must pass provision, independent verification and a real editor capability run. For a game, match the current sources, loaded modules, map and PIE run before crediting an interaction. Capture one intended player input and the resulting feedback for each implemented stage. Report unobserved mechanics separately. The creator decides whether the game is enjoyable.

## Results for the released runtime

The [Windows regression](https://github.com/yangskin/PlayableRelay/actions/runs/50861652317) passed after a first candidate exceeded the 800-word expert limit. Only the expert and review text changed after the [clean Windows installation](https://github.com/yangskin/PlayableRelay/actions/runs/50860991143) and [isolated Memory Hub](https://github.com/yangskin/PlayableRelay/actions/runs/50860996489) checks. The [runtime](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev42) and [expert](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.34) point at the same source revision.

- An independent Windows UE 5.9 host reproduced the initialization ZIP digest and passed the development cycle and editor workflow tests. Reading the original build logs classified process exits, access denial and a missing include separately.
- The neutral project produced a successful serial UBT log with both requested switches. The editor capability suite passed the engine and project symbol checks, verified identity, reused the current build and observed an actual PIE controller and possessed pawn. The empty level reported an unconfirmed default mode. A probe explicitly expecting the observed mode produced ten stationary samples and a blank scene.
- A separate serial build during active PIE stopped play, checkpointed a clean map, exited the original process, rebuilt and loaded the same map under a different PID. The next build reused those modules without UBT. The checkpoint had no dirty packages. This run did not exercise saving unsaved work.
