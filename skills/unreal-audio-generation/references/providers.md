# Audio provider contracts

## Local setup

Run [the entry commands](../SKILL.md) in the chosen project. If Python is missing, use the executable reported by the project's `.playablerelay\runtime\relay.cmd tool-python`. The CLI uses the standard library. Cloud submission and recovery need Windows for current-user DPAPI. Local SFX, inspection and PCM16 cuts need neither cloud service.

```powershell
& $py $audio init
& $py $audio doctor
```

`init` prints the local path and creates a blank file only if missing. Have the creator open **config.local.json** next to **SKILL.md** in their own editor. This is plaintext. Restrict access to the local user. Check the skill's Git ignore rule or equivalent workspace exclusions before entering keys. Exclude this file and editor backups from sync, exports and attachments. Never display its contents or use command-line secrets. The CLI reads only this file, without inheriting credentials from another project or the environment.

| Local field | What to enter |
|---|---|
| `qwen_api_key` | Qwen AI Platform API key for the selected region |
| `qwen_region` | `cn-beijing` by default, `ap-southeast-1` for Singapore, or `legacy` only for existing accounts using maas.qianwenaiapi.com |
| `tokenhub_api_key` | Tencent Cloud TokenHub API key with access to the chosen MiniMax music model |

Leave unused keys blank. [Qwen setup](https://platform.qianwenai.com/docs/api-reference/preparation/api-key) and [Tencent prerequisites](https://cloud.tencent.com/document/product/1823/135323) cover service access. A configured flag means a nonempty local value. Only an authorized call can establish entitlement. If missing, ask in the creator's language, for example “Do you have Qwen speech or TokenHub music access? Enter the matching key in the local file and tell me when ready. For a different API, share its public docs or a redacted sample.”

## Speech

```powershell
& $py $audio voice --name Guide01 --text 'Lift the gate.' --language en --direction 'Quiet urgency. Stress the verb.'
& $py $audio voice --name Guide02 --text-file .\line.txt --language zh --voice longanlingxi_v4 --rate 1 --seed 24
```

These preview locally. Add `--submit` to the selected command once authorized. Only text, direction and synthesis settings go to Qwen. No reference recording is uploaded. Prefer UTF-8 files for localized lines. The default [Qwen Audio 4 TTS](https://platform.qianwenai.com/docs/api-reference/speech-synthesis/qwen-audio-tts/http-api) uses the [system voice](https://platform.qianwenai.com/docs/developer-guides/speech/voice-list/qwen-audio-tts) shown above. Choose a voice suited to the role and language. Keep language in `--language` and performance in `--direction` (100 units, Han characters count twice). Rate spans 0.5 to 2, seed 0 to 65535. A seed improves consistency without guaranteeing identical takes.

For [Next](https://platform.qianwenai.com/docs/api-reference/audio-generation) pass `--model qwen-audio-3.1-tts-next` and an optional speaker direction. It wraps the line in a text prompt, capped here at 3000 characters. For Plus pass `--model qwen-audio-3.1-tts-plus --voice <compatible-ID>`. Omit language for both. Keep private voice profiles local and use only authorized voices. Check the actual words, onset, end consonants, pauses and full-scale samples in the returned 48 kHz mono PCM16 WAV.

## Music

```powershell
& $py $audio music --name Harbor01 --prompt 'Original instrumental harbor theme, 96 BPM, 4/4, brushed drums, sparse reeds, space for speech, clear downbeat'
& $py $audio music --name Credits01 --model minimax-music-v2.6 --lyrics-file .\lyrics.txt
```

Use original material or authorized supplied lyrics. [TokenHub MiniMax](https://cloud.tencent.com/document/product/1823/135323) defaults here to `minimax-music-v3.0` and instrumental. Use a prompt up to 2000 characters. For vocals choose either `--auto-lyrics` with a prompt or a UTF-8 lyrics file up to 3500 characters with optional prompt. Append `--submit` to the chosen preview for one approved generation. Keep the MP3 master. With FFmpeg available the helper also decodes a 48 kHz stereo WAV. Set cuts, bars and sample format locally in [prepare](production.md). A tempo prompt does not ensure a sample grid.

## Recovery

Check `Saved/Reviews/UnrealAudio/<name>/` first. If a master exists, inspect it or run `prepare` with a new name. After a successful HTTP response the helper saves an encrypted receipt before requesting media. If only the receipt exists, use the original Windows account and project.

```powershell
& $py $audio recover --name Guide01
```

Recovery reads the same receipt and can fetch media without another generation POST or API key. Act promptly. Qwen links last up to 24 hours and TokenHub links 12 hours. Keep receipts private. For a timeout, empty reserved folder, incomplete status or expired link, check usage and the provider console before deciding on a new take. On 401/403 check the selected account, region and model access. Never silently retry, switch accounts or follow redirects.

## Another provider

Ask for the operation (speech, music or SFX), public API docs, model, region, authentication scheme, redacted request and success/error bodies, billing and data retention. Remove tokens, private hosts, signatures, raw recordings and account identifiers from examples. If only source audio is available, prepare it locally.

For an authorized extension, implement a named adapter in `scripts/providers.py` and route it explicitly in `scripts/audio.py`. Add a blank key field to `DEFAULTS` and a presence flag to `doctor`. Existing users add the new field locally without replacing their file. Verify the API contract independently. Pin trusted HTTPS API and media hosts, keep credentials on the API host, and validate limits, completion status, codec and duration. For asynchronous jobs persist an encrypted job identifier and resume polling with a deadline. Keep preview offline and submission explicit. Test with fake credentials and mocked success, timeout, refusal, redirect, malformed data and resume before a live request. Update the skill references and managed file list if adding files. Report unsupported operations precisely.
