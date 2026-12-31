# Review takes and sound design

Use the [PowerShell variables](../SKILL.md) from the entry point. Every new take writes under `Saved/Reviews/UnrealAudio/<name>/`. Choose an unused ASCII name starting with a letter, up to 64 letters, digits, underscores or hyphens. Keep the source separate. Saved is disposable. Once approved, retain the editable master and recipe in the team's source library before [Unreal integration](unreal.md).

## Sound effects

Identify the action, material, weight, perspective and visual contact frame. A short transient identifies contact, a lower body conveys mass and a sparse tail establishes the space. Leave room for in-engine reflections. For UI, preserve a distinctive attack at low playback levels. For a moving emitter keep the dry source mono and let the listener determine the pan.

```powershell
& $py $audio sfx --name Switch01 --preset click --pitch 1.1
& $py $audio sfx --name Landing01 --preset impact --seconds 0.55 --seed 13
& $py $audio sfx --name Pass01 --preset whoosh
& $py $audio sfx --name Vent01 --preset hiss
```

These are procedural starting points. For detailed Foley use cleared local recordings. Put a UTF-8 JSON recipe next to mono PCM16 stems. Paths are relative to the recipe directory. This example keeps the latch crisp and delays the body slightly.

```json
[
  {"file":"Latch.wav","offset":0.012,"gain_db":-2},
  {"file":"Plate.wav","delay":0.018,"gain_db":-6,"speed":0.86}
]
```

```powershell
& $py $audio sfx --name Gate01 --layers .\gate.json --seconds 0.75
```

Set length to 0.05–8 seconds. Source offset and onset delay use seconds. Speed and global pitch each range from 0.5 to 2 and change playback duration. Rendered effects use 48 kHz mono PCM16 with brief edge fades and peak protection. Check tails after changing speed. Keep alternate takes, vary only where it supports recognition, and audition repeated triggers in the busiest scene.

## Cuts and format

```powershell
& $py $audio prepare --name Lift01 --input .\Lift.wav --start 0.12 --seconds 0.55
& $py $audio prepare --name Loop01 --input .\Harbor.wav --start 2.5 --bars 8 --bpm 96 --beats-per-bar 4
& $py $audio inspect --input .\StereoCapture.wav --start 1.2 --seconds 0.5
```

Use PCM16 mono or stereo directly. MP3, other bit depths, channel changes and resampling need FFmpeg. Use a trusted executable on PATH or pass it before the command. If needed, obtain the pinned media tools from the installed runtime.

```powershell
$media = & .\.playablerelay\runtime\relay.cmd prepare-media-tools | ConvertFrom-Json
& $py $audio --ffmpeg $media.ffmpeg prepare --name Score01 --input .\Score.mp3 --hz 48000 --channels 2
```

Verify `status` is `ready` before using the media tools. PCM16 WAV preserves rate and channel count unless overridden. For other formats state the target explicitly, especially for point sources. Keep the original stereo mix even when a custom loader needs mono. Check the loader's header, rate, channels, bit depth and exact sample count. For standard [Sound Wave import](https://dev.epicgames.com/documentation/unreal-engine/importing-audio-files?application_version=5.9), avoid repeated lossy encodes.

## Musical timing and evidence

Measure the actual first downbeat and check drift against a late bar. Use the same beat unit for BPM and beats per bar. Round once at the end of `frames = sample_rate * bars * beats_per_bar * 60 / bpm`. At 96 BPM, eight four-beat bars span 20 seconds or 960,000 frames at 48 kHz. Cuts start at the rounded frame and exclude the end frame. The helper neither time-stretches nor aligns beats. Align stems to the same origin and duration. If needed, edit a matching tail over the lead-in before the next downbeat to preserve the new attack. Audition two wraps, transitions from different bars, and the mono fold-down. A silent boundary alone cannot prove a clean loop.

`inspect` measures the selected PCM16 window. Sample peak and per-channel RMS are in dBFS. Null means silence. Investigate full-scale samples, flat tops and cancellation before adding gain. For loudness comparisons measure integrated LUFS and true peak separately with a suitable meter. Match listening levels and compare versions against the same gameplay recording. Document source rights, model and non-secret settings, event or line ID, locale, revision, source hash, time range, channels, rate, frames, gain and listening notes. Keep private scripts, signed links and credentials out of shared evidence.
