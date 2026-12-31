# P111 skill migration to a neutral UE 5.9 project

## Audio follow-up

The [English audio skill](../../skills/unreal-audio-generation/SKILL.md) combines `qwen-voice` and `rail-audio`. Qwen supplies speech and Tencent TokenHub MiniMax supplies music. Procedural one-shots and user-supplied layers replace dependencies on game recordings. The project journal, dialogue design, mix, radio, soundscape and stereo checks informed the [production](../../skills/unreal-audio-generation/references/production.md) and [Unreal](../../skills/unreal-audio-generation/references/unreal.md) guides. Character profiles, assets, credentials, custom loader format and fixed tempo stay in the source project.

Run `python tests/audio_generation.py --ffmpeg <executable>` for local audio, simulated HTTP and Windows recovery checks. Without FFmpeg the MP3 conversion test is skipped. Run `tests/reusable_skill_audit.py --project <neutral-project-directory>` after installation. These checks cover file delivery and contracts. Provider entitlement, listening and live engine playback require separate evidence.

### Windows candidate dev50

Two builds produced the same [initialization digest](../../clients/playablerelay-start/release.json). The archive and neutral project audit matched 67 files in 18 skills. The dev49 upgrade preserved customized instructions. The four client archives at 1.0.44 and the standard WorkBuddy expert at 1.0.36 reproduced from the same initialization ZIP. Codex discovered the project skill in an isolated profile. The WorkBuddy project install helper hit a Windows directory move denial on its first run and passed in a fresh workspace on retest.

The isolated local Git/LFS clone included the skill without a credential file. A stopped test Gitea instance failed to restart during transfer with the host's bundled Git 2.45.2. Using Git 2.56.0 in the test process, the same saved revision pushed and matched remote readback. The clone produced a 5,760-frame, 48 kHz mono PCM16 click. Both cloud previews stayed offline. Nine audio checks passed with FFmpeg. This does not establish a paid generation, hosted client import or UE playback.

## Development candidate dev18

The historical audit below describes dev15. The new [model generation skill](../../skills/unreal-model-generation/SKILL.md) covers TokenHub Hy3D and Tripo, Blender Lab MCP, browser GLB conversion and deterministic PBR preparation. The project implements the selected AssetCustoms behavior independently in two bound actions. It does not redistribute the GPL plugin, its game presets, a Substance Painter bridge or Blender Lab code. See the [validation record](assetcustoms-dev18.md).

The donor revision is `bbcad7e84122`. It has 44 tracked canonical `.agents/skills/*/SKILL.md` entries. All 44 corresponding CodeBuddy entry documents have the same bytes. Three additional tracked entry documents belong to the trace CLI. The audit unit is a skill entry and its required dependencies. The installed creator project has one canonical English skill directory. Private service configuration, old engine paths and game-specific content remain in the donor.

| Donor entry | English destination or deployment decision |
| --- | --- |
| unreal-blueprint | unreal-blueprint covers graph links, class defaults, widget bindings, compile and readback. |
| unreal-cpp | unreal-cpp covers target selection, UBT databases, clangd definition lookup, build and runtime diagnostics. The donor's persistent LSP server and its extended query methods are outside the shipped API. |
| unreal-material | unreal-material covers graph and instance ownership, references, shader diagnostics and appearance. |
| unreal-niagara | unreal-niagara covers stack inputs, parameter ownership, bounds, compile and timed observation. Discover capabilities on the actual engine. |
| unreal-python | unreal-python covers embedded Python and reflected APIs through named project operations. Donor private packages and attach-only debugging need separate installation. |
| ue-editor-restart | unreal-editor covers project identity, pending saves, PIE, a guarded shutdown and reopening. |
| ai-evidence-handoff, p111-test-evidence-runner, p111-test-dispatch | unreal-validation and unreal-memory preserve versioned evidence, test identifiers and handoff. Dispatch to a device or service requires its own integration. |
| compare-screenshots, screenshot-critique, p111-recording-review | unreal-visual-review covers aligned frames, UMG, visual defects and corresponding log times. |
| art-direct-imagegen, design-with-images | unreal-visual-review retains the approved reference, dimensions and implementation comparison. Image generation requires a separately available provider. |
| openspec-explore, openspec-propose, openspec-update-change, openspec-apply-change, openspec-deliver-change, openspec-sync-specs, openspec-archive-change | unreal-sdd covers each phase and preserves the creator's selected specification space. OpenSpec CLI remains optional. |
| ai-pair-dev-sync, p111-hub-local-task, p111-supervised-execution | unreal-memory, unreal-editor and the Lisp SOP retain local task context, decision records, checkpoints, exact instance values and evidence. Remote synchronization requires a connected Memory Hub. |
| p111-a2a-bootstrap, p111-agent-relay, p111-codex-task-receiver, p111-task-scheduler, p111-native-codebuddy | Deployment depends on named hosts, relay services, scheduling or client-specific credentials. Use the neutral project MCP configuration and supported client onboarding. No private relay or scheduler is installed. |
| p111-flow-smoke, p111-dual-smoke, p111-ljc-multiplayer-soak, p111-network-room-capture | unreal-validation retains test selection, repeatability and evidence. The donor maps, room service, second client and multiplayer assertions are specific fixtures. |
| p111-ljc-20-hit-perf-test, perf-report | unreal-validation retains reproducible conditions, frame-time measurements and distinct Game, Render and GPU evidence. The scenario, performance baseline and trace analyzer are separate dependencies. |
| p111-generate-3d-model, p111-character-emote, p111-add-weapon | unreal-asset-reimport covers editable sources, axes, material slots, retained skeletons and animation verification. Specific generators, rigs, gameplay classes and data tables require the owning project. |
| p111-ui-assembly | unreal-blueprint and unreal-visual-review cover UMG binding, layout, input and screenshot evidence. Donor widgets and art are game content. |
| p111-ga3-udt-delivery, p111-ga3-udt-device | Private device and delivery services need authenticated endpoints, project settings and target hardware. |
| bkci-build-repair-loop, bugly-crash-repair-loop, bugly-feedback-repair-loop | Private CI and incident services need project-specific pipelines, identifiers and authorization. Use local build, named tests and project memory for locally reproducible issues. |
| Tools/utrace-cli: utrace-analyze, utrace2sqlite-bootstrap, utrace2sqlite | Optional external trace processing. The neutral project has no bundled trace converter. The adjacent framepro2sqlite directory contains a script and README, without a tracked skill entry. |

## Memory and agent instructions

The creator's root `AGENTS.md`, the `unreal-memory` entry, and the Memory server's MCP initialization response all describe task context, scoped writes and readback. The readiness check connects twice, validates the initialization text, writes a decision and checkpoint, and retrieves the task record from the second process. These checks establish delivery of the instructions and working storage. Model behavior in an individual client is a separate observation.

## Engine and tool boundaries

The local 5.9 source checkout at `32e0d4024481` declares Epic's experimental `ModelContextProtocol` plugin enabled by default and dependent on `ToolsetRegistry`. Its `NoRedist` flag is retained by Epic. The separate outbound `MCPClientToolset` defaults to disabled. PlayableRelay uses the engine's installed binaries and never distributes those Epic components. Native catalog discovery goes through `project.discover_editor_tools` on the bound UEEditor MCP. Editor actions use the schemas advertised by that project.

The UE 5.9 UBT implementation of `GenerateClangDatabase` filters translation units and emits the working directory and compiler arguments. The project generates fresh databases from the installed build. Each definition request returns the executable version and an existing source location. The stable project index also supports an IDE's own clangd client. [clangd project configuration](https://clangd.llvm.org/config) · [clangd installation](https://clangd.llvm.org/installation)

The baseline Windows installer selects MSVC, the Windows SDK and the .NET Framework SDK. clangd availability is checked when semantic navigation is used. Lookup searches PATH, a standard LLVM installation and Visual Studio installations reported by vswhere. This host already had LLVM and Visual Studio Clang tools. A clean-machine unattended LLVM installation and a persistent cross-project index have separate deployment requirements.

## Windows acceptance on December 4, 2026

The installed engine was UE 5.9.0 CL 60738873. The editor plugin revision was `2fcdeaafe6fbe59344c4996b2511e64cc5ad7c57` and the Memory server revision was `46e1a084f1099b9f7c713bf67c610971efd58be0`. The neutral initialization ZIP was `0.2.0.dev15`, SHA-256 `bf56ee50386d3294971fb6c3ff3d3fd390e933c5be99ae762db43966caa458db`. Independent builds reproduced this digest.

| Check | Observation |
| --- | --- |
| Project delivery | The standalone Windows initializer provisioned a neutral project and the independent verification returned ready. Build, local Git/LFS, Memory, editor actor query and the seed PIE assertion passed. |
| Agent instructions | Codex CLI 0.173.0-alpha.4.1 rendered the installed root instructions in model-visible input using `codex debug prompt-input`. The rendered message contained task-context acquisition, token reuse, pre-commit record writing and readback. An independent client received the English Memory instructions in the MCP initialization response and obtained both a token and task ID from the minimal request. |
| Local memory | The project used deterministic rendering with LLM disabled. A fresh process retrieved a task-attributed shared decision. The Memory integration and Lisp SOP suites also passed, including restart and recovery. Hosted task assignment was outside this local check. |
| Native Epic server | The bound discovery action initialized protocol 2025-11-25 and listed 4 top-level tools. The final live catalog contained 106 toolsets, including Niagara, Python scripting, materials and scene capture. It returned detailed schemas for 32 selected toolsets. The receipt recorded two busy retries during listing. |
| Bound UEEditor MCP | The stdio endpoint advertised 7 tools and 192 registered actions. Live operations read the project identity and actors, captured the viewport, ran PIE, returned an H.264 recording and associated log timeline, and closed the editor by its expected PID. Blueprint and material actions were discoverable. Niagara and Python had no matching standalone action in this registry. A native catalog entry alone does not validate authoring through this endpoint. |
| 3D assets | A separate disposable project imported a 240-triangle FBX, rendered a 256 × 256 preview, saved a custom thumbnail and exported it again after restarting the editor. The two exports had the same digest. An independent Node stdio client exercised the same server. The visual test used a candidate with the same editor plugin, asset workers and capture code. The final revision changed the Memory probe and read-only native catalog discovery. |
| C++ navigation | Two successive index builds published the same stable database location with 25 target entries. clangd 21.1.8 resolved a project call to `RelaySample.h:18` and an engine call to `GameFramework/Actor.h:1926`. The IDE-mode check automatically found the database and returned zero diagnostics for `RelaySample.cpp`. The check exercised the language server without starting an IDE GUI. |

The first unpacked package exposed a missing module during stdio startup. Loading the verified C++ helper from the installed runtime fixed the failure. The first IDE check found an incomplete input component type and builtin headers inherited from a different Clang version. The source now includes its own dependency, and the seed clangd config lets each clangd use its matching builtin headers. The Windows seed disables the optional Android file-server plugin, which otherwise writes a device-specific token into the tracked engine configuration on editor startup.

To repeat the project checks, run `tests/ue59_project_capabilities.py --project <neutral.uproject> --output <new-report-directory>` after verification, using Python 3.11 or later on the Windows host. The test connects to the project's installed servers and checks both project and engine definitions. Its JSON, media and logs stay on the test machine.

On a repeat run the native server returned its editor slow-task error while describing toolsets after a successful list. Both read-only calls now retry that specific response within the startup deadline. Other errors return immediately. The real first failure and its successful retest are distinct from the simulated retry and timeout regression in `tests/native_catalog_retry.py`.
