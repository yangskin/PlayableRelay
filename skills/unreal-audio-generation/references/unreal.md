# Unreal Engine 5.9 audio

## Find the actual playback path

Trace one event from its owner through the selected clip, component, listener, effects, mix and device. Check enabled plugins, target platform and the team's existing middleware or custom loader. Keep working choices. A generated WAV has no gameplay trigger.

For editor work follow [editor access](../../unreal-editor/SKILL.md). Verify the exact project and live PID on bound stdio. Use `project.native_search` by intended result, `project.native_schema` for actual inputs and `project.native_call` with matching access. Combine native tools for asset lookup, property readback, import, wiring, save and reload. State the specific missing operation before a named extension. Never replay failed, denied or uncertain actions through another provider, script or launch.

Before import, check [asset purpose and dependencies](../../unreal-asset-naming/SKILL.md). Move approved source copies out of disposable reviews. For a new Sound Wave, verify channels, duration, compression, loading and loop behavior. For replacement preserve the asset identity, references, tuning and reimport source. Record source, rights, event consumers and evidence in the team's index or `Design/Assets.md`. For custom streaming verify the loader and source staging contract separately.

## Select a source and its lifetime

| Intent | Starting point | Check |
|---|---|---|
| Fixed UI cue or narration | Non-spatial Sound Wave or existing Sound Cue | Plays once per local event, follows the right volume control |
| Repeated impact | Mono variants, randomized selection, small gain or pitch variation | Attack aligns with contact and tails survive bursts |
| Engine, wind or moving ambience | Retained Audio Component on the real emitter, smoothed speed or intensity inputs | No restarts each tick, fade out on stop, teardown or travel |
| Adaptive music | Stereo layers or sections with a shared transport | No doubled music on reset or travel |
| Character speech | Stable line ID with speaker, listener context, locale and source take | Subtitle, mouth movement and interruption match actual playback |

For dynamic sources, [MetaSounds](https://dev.epicgames.com/documentation/unreal-engine/metasounds-quick-start?application_version=5.9) can mix transient, body and tail, filter noise, or crossfade loop layers. Use a MetaSound Source with exposed inputs. Initialize before play, smooth continuous values and trigger discrete attacks once. For one-shots signal On Finished after the audible tail. Give persistent graphs an explicit owner and stop path. Keep plugin availability and target support visible.

For music, separate intro, repeatable bed, transition and ending. Preload the next section and schedule `PlayQuantized` against a shared [Quartz clock](https://dev.epicgames.com/documentation/unreal-engine/overview-of-quartz-in-unreal-engine?application_version=5.9) with matching tempo and meter. Schedule ahead of the boundary. Use game callbacks for presentation, leaving sample timing to the audio renderer. Test requests just before and after the boundary, cancellation, pause and rapid state changes. Check for drift or decoder gaps over multiple wraps.

## Dialogue and effects

Map the script revision to line ID, trigger, locale, alternate, speaker, subtitle, priority, expiry and interruption rule. Use the project's dialogue table or Dialogue Voice and Dialogue Wave contexts where appropriate. See [localization](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-localization-in-unreal-engine). Align subtitles and lip envelopes to the measured dry take, accounting for playback offset. Test missing translations, skips, resume and replacements.

Advance an alternate only on actual playback. Let urgent warnings interrupt chatter. Drop stale reactions and cancel queued lines when the scene ends. Clear the outgoing caption, lip envelope and ducking on interruption. Guard finish callbacks with the current playback identity so an old line cannot stop its replacement.

Use a dry, centered path for headset communications and a spatial emitter at the mouth for nearby characters. For a radio sound, try a dedicated source effect chain with a high-pass around 350–420 Hz, presence near 1.7 kHz, gentle saturation and low-pass around 3 kHz. Add a short gated squelch on open or close. Level-match against bypass and widen the band if consonants disappear. Keep original speech and lip analysis dry. Check the active preset chain before applying another filter.

## Spatial placement and event density

- Confirm where the listener is during gameplay, camera cuts and spectator views. For a remote camera decide whether the avatar or camera defines position and orientation. Track a moving socket for the source and start impacts at the actual hit point. Keep emitted tails in world space where appropriate.
- Use a mono point source and a shared [Sound Attenuation](https://dev.epicgames.com/documentation/unreal-engine/sound-attenuation-in-unreal-engine?application_version=5.9) asset. Set inner radius and falloff against measured distances. Choose speaker panning or a supported binaural plugin for headphones. Tune near-field spread to avoid abrupt flips during close passes. Check left, center, right, behind and above with a fixed listener and during rotation.
- Keep a direct path. Add distance-dependent air absorption, smooth occlusion gain and low-pass, then send to a room or outdoor reverb. Test a clear line of sight, a wall and a doorway separately. A zone reverb alone models no wall obstruction. Avoid doubling baked reflections, panning or attenuation.
- For moving sources, drive mechanical loops from actual speed and Doppler from relative radial motion. Convert position units consistently. Clamp, smooth and reset on teleports. Avoid a second pitch shift when the active spatializer already supplies Doppler.
- Use per-emitter event identity to suppress duplicates from predicted and confirmed events. Distinct simultaneous sources must remain audible. Group [Sound Concurrency](https://dev.epicgames.com/documentation/unreal-engine/sound-concurrency-reference-guide?application_version=5.9) by importance and owner. Check Max Count, Retrigger Time, resolution rule and Voice Steal Release Time. Active silent components can consume slots. Protect primary impacts and warnings while limiting distant layers.

## Routing and dynamic mix

Start with independent dialogue, music, action, ambience and UI paths in the existing [Audio Mixer](https://dev.epicgames.com/documentation/unreal-engine/audio-engine-overview-in-unreal-engine?application_version=5.9). Use source effects for the emitter and [submix effects](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-submixes-in-unreal-engine) for shared EQ, dynamics and returns. Trace the base output and auxiliary sends to avoid duplicating the dry path. For a wet-only return, test send gain in isolation. Keep headroom when many voices coincide.

For dialogue ducking, key a dynamics processor on the music submix from the dialogue submix or an audio bus. In native 5.9 builds check `USubmixEffectDynamicsProcessorPreset::SetExternalSubmix` or `SetAudioBus`. Tune threshold on actual speech, use enough attack to avoid losing the first syllable and release between phrases without pumping. Alternatively use [Audio Modulation](https://dev.epicgames.com/documentation/unreal-engine/audio-modulation-overview-in-unreal-engine?application_version=5.9) Control Buses and Bus Mixes for state fades, retaining independent player volume controls. Check restoration after every exit, including skips. Avoid stacked ducking.

Drive weather layers, surface texture and filter brightness from the same simulation values as the visuals. Separate close detail, diffuse bed and localized moving emitters. Crossfade wind, rain and environment independently. For runtime submixes register once per world and release on teardown. Check a second PIE session for leaked loops or duplicate buses.

## Listen and verify

1. Repeat a short scene with known event times, listener transform and output layout. Capture both quiet and worst-case overlap. Log emitter ID, actual start/stop, location, selected variant, gain, priority and virtualized or stolen voices.
2. If enabled, use [Audio Insights Signal Flow and meters](https://dev.epicgames.com/documentation/unreal-engine/routing-mixing-in-metering-with-audio-insights-in-unreal-engine) to trace active sources, buses, sends and output. Compare isolated submix recordings to the unmodified master at the same timestamps. Check source gain, route and device before boosting a quiet sound.
3. With stereo panning, measure equal-distance left, center, right and crossing windows using [inspect](production.md). Leave buffer time around transitions. Expect positive left-minus-right for left, near balance at center and negative for right. A silent channel needs separate inspection. Use thresholds calibrated to the device and mix. Levels alone cannot prove front/back, height or binaural perception.
4. Listen to the dry and processed versions, loop seam, distant detail, speech over music and repeated inputs. Check clipping, tails, return to normal mix and frame cost. Report build, saved readback, PIE, digital capture and listening device separately. A successful software capture does not confirm physical output. Follow [validation](../../unreal-validation/SKILL.md) and skip packaging unless requested.
