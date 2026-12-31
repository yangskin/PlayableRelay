---
name: unreal-audio-generation
description: Create Unreal Engine sound effects, BGM, Qwen TTS dialogue and narration, prepare local WAVs, connect Tencent TokenHub MiniMax or another audio API, and verify spatial audio, effects and mixes.
---

# Unreal audio generation

Identify the event, speaker or music state, intended duration, language, loop or one-shot, listener and deliverable. Reuse approved sources and the project's audio conventions. Keep a review take separate from game integration. Follow the project's brief, task and [asset management](../unreal-asset-naming/SKILL.md) rules.

Run from the directory containing one project descriptor with Python 3.11+ or PlayableRelay tool Python. In PowerShell set `$py` to the trusted interpreter and `$audio` to the installed entry point.

```powershell
$py = 'python'
$audio = '.\.agents\skills\unreal-audio-generation\scripts\audio.py'
& $py $audio doctor
```

- For character lines or narration use [Qwen speech](references/providers.md#speech). Preserve approved words. Use text direction first and keep dry takes for subtitles and lip sync.
- For original BGM or songs explicitly requested with MiniMax use [Tencent TokenHub](references/providers.md#music). For general music requests use the available Sound skill by default. Respect the creator's selected workflow.
- For UI, impacts, movement or ambience use [local sound design and preparation](references/production.md). Use authorized recordings, offline synthesis or a suitable available SFX service. The MiniMax music endpoint covers music.
- For Unreal routing, MetaSounds, Quartz, dialogue, effects, 3D playback or mix diagnosis read [Unreal audio](references/unreal.md) and [editor access](../unreal-editor/SKILL.md) before editor work.

When a requested API is unconfigured, point the creator to [local setup](references/providers.md#local-setup). Ask them to enter the needed key privately in this skill's root `config.local.json`. Never ask for a key in chat. If they have another service, request a documentation link or redacted example and follow [adding a provider](references/providers.md#another-provider). Continue local work where useful.

Cloud commands preview offline. Use `--submit` only for the authorized provider, content and cost. On an uncertain result [recover](references/providers.md#recovery) before any new request. Keep secrets and signed URLs out of logs, manifests and Memory.

Return the take path, measured duration, format, source rights and remaining checks. Distinguish generation, file validation, listening, saved assets, PIE playback and device checks. Never infer audibility from a successful build or an active component.
