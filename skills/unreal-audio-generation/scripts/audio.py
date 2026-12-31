"""Prepare Unreal review audio in the current project. Cloud calls default to offline preview."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import wave

# PlayableRelay's isolated tool Python omits the script directory.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pcm
import providers


def parse(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ffmpeg", type=Path, help="Trusted local FFmpeg executable instead of PATH.")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Check local configuration only.")
    commands.add_parser("init", help="Create the blank skill-local config once.")
    take = argparse.ArgumentParser(add_help=False)
    take.add_argument("--name", required=True, help="New take name, or the original name for recovery.")
    cloud = argparse.ArgumentParser(parents=[take], add_help=False)
    cloud.add_argument("--submit", action="store_true", help="Send one authorized, possibly billable request.")
    voice = commands.add_parser("voice", parents=[cloud], help="Qwen speech.")
    line = voice.add_mutually_exclusive_group(required=True)
    line.add_argument("--text")
    line.add_argument("--text-file", type=Path)
    voice.add_argument("--model", choices=providers.VOICE_MODELS, default=providers.VOICE_MODELS[0])
    voice.add_argument("--voice", help="Voice ID. The v4 default is longanlingxi_v4.")
    voice.add_argument("--direction", default="")
    voice.add_argument("--language", help="One v4 language hint, e.g. zh or en.")
    voice.add_argument("--rate", type=float, default=1)
    voice.add_argument("--seed", type=int, default=24)

    music = commands.add_parser("music", parents=[cloud], help="Tencent TokenHub MiniMax music.")
    music.add_argument("--model", choices=providers.MUSIC_MODELS, default=providers.MUSIC_MODELS[0])
    music.add_argument("--prompt", default="")
    words = music.add_mutually_exclusive_group()
    words.add_argument("--lyrics-file", type=Path)
    words.add_argument("--auto-lyrics", action="store_true")
    commands.add_parser("recover", parents=[take], help="Read one encrypted response without generating.")

    fx = commands.add_parser("sfx", parents=[take], help="Synthesize or layer a local one-shot.")
    sound = fx.add_mutually_exclusive_group(required=True)
    sound.add_argument("--preset", choices=pcm.PRESETS)
    sound.add_argument("--layers", type=Path, help="UTF-8 JSON array of mono WAV layers.")
    fx.add_argument("--seconds", type=float)
    fx.add_argument("--pitch", type=float, default=1)
    fx.add_argument("--seed", type=int, default=24)

    local = argparse.ArgumentParser(add_help=False)
    local.add_argument("--input", type=Path, required=True)
    local.add_argument("--start", type=float, default=0)
    length = local.add_mutually_exclusive_group()
    length.add_argument("--seconds", type=float)
    length.add_argument("--bars", type=int)
    local.add_argument("--bpm", type=float, help="Beats per minute, required with bars.")
    local.add_argument("--beats-per-bar", type=int, default=4)
    commands.add_parser("inspect", parents=[local], help="Measure a PCM16 WAV or a time window.")
    prep = commands.add_parser("prepare", parents=[local, take], help="Trim or convert local WAV/MP3.")
    prep.add_argument("--hz", type=int, choices=(16000, 22050, 24000, 32000, 44100, 48000, 96000))
    prep.add_argument("--channels", type=int, choices=(1, 2))
    return cli.parse_args(argv)


def window(args):
    if not 0 <= args.start <= 86400:
        raise ValueError("Check start time.")
    if args.bars is not None:
        if not (1 <= args.bars <= 86400 and args.bpm and 0 < args.bpm <= 1000
                and 1 <= args.beats_per_bar <= 64):
            raise ValueError("Supply positive bars, BPM and beats per bar.")
        seconds = args.bars * args.beats_per_bar * 60 / args.bpm
    elif args.bpm is not None or args.beats_per_bar != 4:
        raise ValueError("BPM and meter require --bars.")
    else:
        seconds = args.seconds
    if seconds is not None and not 0 < seconds <= 86400:
        raise ValueError("Check excerpt duration.")
    return seconds


def save(path, data):
    with path.open("xb") as stream:
        try:
            stream.write(data)
            stream.flush()
        except OSError:
            stream.close()
            path.unlink(missing_ok=True)
            raise


def write_wave(folder, clip, data=None):
    info = clip.metrics()
    if info["peak_dbfs"] is None:
        raise ValueError("Silent audio. Check the selected range.")
    path = folder / (folder.name + ".wav")
    save(path, data if data is not None else clip.wav())
    return {"wav": str(path), **info}


def complete(folder, provider, raw, binary):
    pending = folder / (provider + ".dpapi")
    data, duration = providers.decode(provider, raw)
    if provider == "qwen":
        data, clip = pcm.speech_wav(data, duration)
        result = write_wave(folder, clip, data)
        pending.unlink()
        return result
    master = folder / (folder.name + ".mp3")
    save(master, data)
    result = {"mp3": str(master)}
    if binary:
        result.update(write_wave(folder, pcm.convert(master, binary, 48000, 2)))
    else:
        result["next"] = "MP3 saved. Use prepare with FFmpeg to decode and verify it."
    pending.unlink()
    return result


def read_script(path):
    if providers.CONFIG.is_file() and path.samefile(providers.CONFIG):
        raise ValueError("The local API configuration cannot be sent as speech or lyrics.")
    return path.read_text("utf-8-sig")


def cloud(args, folder, binary):
    settings = providers.config()
    if args.command == "voice":
        provider = "qwen"
        line = read_script(args.text_file) if args.text_file else args.text
        body = providers.speech(args.model, line, args.voice, args.direction,
                                args.language, args.rate, args.seed)
        info = {"characters": len(line), "region": settings["qwen_region"]}
    else:
        provider = "tokenhub"
        lyrics = read_script(args.lyrics_file) if args.lyrics_file else None
        body = providers.music(args.model, args.prompt, lyrics, args.auto_lyrics)
        info = {"mode": "custom" if lyrics else "auto" if args.auto_lyrics else "instrumental"}
    info.update(provider=provider, model=args.model, preview=not args.submit,
                configured=bool(settings[provider + "_api_key"]), ffmpeg=bool(binary))
    if args.submit:
        raw = providers.submit(provider, settings, body, folder)
        info.update(complete(folder, provider, raw, binary))
    return info


def run(args):
    if args.command == "init":
        return providers.init_config()
    if sys.byteorder != "little":
        raise ValueError("This PCM tool requires a little-endian host.")
    if args.command == "inspect":
        return pcm.read_wav(args.input.read_bytes()).cut(args.start, window(args)).metrics()
    projects = [p for p in Path.cwd().glob("*.uproject") if p.is_file()]
    if args.ffmpeg and not args.ffmpeg.is_file():
        raise ValueError("Check the trusted FFmpeg executable path.")
    binary = str(args.ffmpeg.resolve()) if args.ffmpeg else shutil.which("ffmpeg")
    if args.command == "doctor":
        settings = providers.config()
        return dict(project=len(projects) == 1, ffmpeg=bool(binary), windows_recovery=os.name == "nt",
                    config_exists=providers.CONFIG.is_file(), qwen_region=settings["qwen_region"],
                    qwen_configured=bool(settings["qwen_api_key"]),
                    tokenhub_configured=bool(settings["tokenhub_api_key"]))
    if len(projects) != 1:
        raise ValueError("Run from a directory with exactly one .uproject.")
    if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", args.name)
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", args.name, re.I)):
        raise ValueError("Use a short ASCII take name beginning with a letter, without paths or extensions.")
    folder = Path.cwd() / "Saved" / "Reviews" / "UnrealAudio" / args.name
    if not folder.resolve().is_relative_to(Path.cwd()):
        raise ValueError("Review output must stay inside the project.")
    if args.command == "recover":
        pending = [folder / (p + ".dpapi") for p in providers.MEDIA_HOSTS if (folder / (p + ".dpapi")).is_file()]
        if os.name != "nt" or len(pending) != 1:
            raise ValueError("Recovery needs one encrypted response and its original Windows account.")
        if any((folder / (args.name + ext)).exists() for ext in (".mp3", ".wav")):
            raise ValueError("Master already saved. Inspect it or use prepare under a new name.")
        raw = providers.protect(pending[0].read_bytes(), decrypt=True)
        return complete(folder, pending[0].stem, raw, binary)
    if folder.exists():
        raise ValueError("Take already reserved. Check for a master or recover before starting a new take.")
    if args.command in ("voice", "music"):
        return cloud(args, folder, binary)
    if args.command == "sfx":
        seconds = args.seconds if args.seconds is not None else pcm.PRESETS.get(args.preset, 1)
        clip = pcm.effect(args.preset, args.layers, seconds, args.pitch, args.seed)
    else:
        seconds = window(args)
        clip = pcm.convert(args.input, binary, args.hz, args.channels).cut(args.start, seconds)
    folder.mkdir(parents=True, exist_ok=False)
    return write_wave(folder, clip)


if __name__ == "__main__":
    options = parse()
    try:
        print(json.dumps(run(options)))
    except (ValueError, OSError, EOFError, wave.Error, TypeError, OverflowError) as error:
        # Do not echo provider responses, paths embedded in exceptions, or file contents.
        message = (str(error) if type(error) in (ValueError, providers.ProviderError)
                   else "Check local files, permissions and audio format.")
        if getattr(options, "submit", False) or options.command == "recover":
            message += " Do not resubmit. Check for a saved master, encrypted recovery or provider usage."
        sys.exit(message)
