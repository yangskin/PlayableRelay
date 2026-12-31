"""Offline PCM16 review, frame-accurate cuts and original sound effects."""
from array import array
from dataclasses import dataclass
import io
import json
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import wave


def dbfs(level):
    return round(20 * math.log10(level / 32768), 2) if level else None


@dataclass
class Clip:
    hz: int
    channels: int
    samples: array

    @property
    def frames(self):
        return len(self.samples) // self.channels

    def cut(self, start, seconds):
        first = round(start * self.hz)
        last = self.frames if seconds is None else first + round(seconds * self.hz)
        if not 0 <= first < last <= self.frames:
            raise ValueError("Range exceeds the recording. Check start and duration.")
        return Clip(self.hz, self.channels, self.samples[first*self.channels:last*self.channels])

    def metrics(self):
        samples = self.samples
        peak = max(map(abs, samples))
        levels = []
        for channel in range(self.channels):
            total = sum(x*x for x in samples[channel::self.channels])
            levels.append(dbfs(math.sqrt(total / self.frames)))
        info = dict(hz=self.hz, channels=self.channels, bits=16, frames=self.frames,
                    seconds=self.frames / self.hz, peak_dbfs=dbfs(peak),
                    full_scale_samples=samples.count(-32768) + samples.count(32767),
                    channel_rms_dbfs=levels)
        if len(levels) == 2 and None not in levels:
            info["left_minus_right_db"] = round(levels[0] - levels[1], 2)
        return info

    def wav(self):
        stream = io.BytesIO()
        with wave.open(stream, "wb") as writer:
            writer.setparams((self.channels, 2, self.hz, 0, "NONE", ""))
            writer.writeframes(self.samples.tobytes())
        return stream.getvalue()


def read_wav(data):
    with wave.open(io.BytesIO(data), "rb") as reader:
        channels, width, hz, frames, _, _ = reader.getparams()
        if channels not in (1, 2) or width != 2 or hz <= 0 or not frames:
            raise ValueError("Expected non-empty mono or stereo PCM16 WAV.")
        buf = reader.readframes(frames)
        if len(buf) != frames * channels * 2:
            raise ValueError("Incomplete WAV.")
    return Clip(hz, channels, array("h", buf))


def speech_wav(data, duration):
    # Only repair the exact pair of streaming placeholders seen on complete Qwen PCM.
    if (len(data) > 44 and data[4:8] == struct.pack("<I", 0x7fffffbf) and
            data[36:44] == b"data" + struct.pack("<I", 0x7fffff9b)):
        data = (data[:4] + struct.pack("<I", len(data) - 8) + data[8:40]
                + struct.pack("<I", len(data) - 44) + data[44:])
    clip = read_wav(data)
    if (clip.hz != 48000 or clip.channels != 1 or
            (duration is not None and not abs(duration - clip.frames / clip.hz) <= .25)):
        raise ValueError("Unexpected speech format or duration. Inspect the provider result.")
    return data, clip


def convert(source, binary, hz=None, channels=None):
    """Keep native PCM when possible. Decode local files only, never playlists or URLs."""
    kind = source.suffix.lower()[1:]
    if not source.is_file() or kind not in ("mp3", "wav"):
        raise ValueError("Provide a local MP3 or WAV.")
    if kind == "wav":
        try:
            clip = read_wav(source.read_bytes())
        except (wave.Error, EOFError, ValueError):
            if not binary:
                raise ValueError("Provide PCM16 WAV or use FFmpeg for other WAV formats.") from None
        else:
            hz = hz or clip.hz
            channels = channels or clip.channels
            if clip.hz == hz and clip.channels == channels:
                return clip
    if not binary:
        raise ValueError("Conversion requires FFmpeg. Run prepare with --ffmpeg before the command.")
    hz = hz or 48000
    channels = channels or 2
    command = [binary, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
               "-f", kind, "-i", str(source.resolve()), "-vn", "-ar", str(hz), "-ac", str(channels),
               "-f", "s16le", "pipe:1"]
    env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "PATH")}
    try:
        buf = subprocess.run(command, check=True, capture_output=True, timeout=120, env=env).stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError("FFmpeg failed. Check the local master and reuse it with prepare.") from None
    if not buf or len(buf) % (2 * channels):
        raise ValueError("No complete audio frames.")
    return Clip(hz, channels, array("h", buf))


PRESETS = {"click": .12, "impact": .65, "whoosh": .85, "hiss": 1.2}


def layer_audio(mix, recipe, rate, pitch):
    """Layer local mono stems into a fixed-length effect in the recipe's directory."""
    layers = json.loads(recipe.read_text("utf-8-sig"))
    if not isinstance(layers, list) or not 1 <= len(layers) <= 16:
        raise ValueError("Provide an array of 1-16 local layers.")
    for index, layer in enumerate(layers, 1):
        if not isinstance(layer, dict) or set(layer) - {"file", "gain_db", "delay", "offset", "speed"}:
            raise ValueError("Check the fields in the layers file.")
        name = layer.get("file")
        if not isinstance(name, str) or Path(name).suffix.lower() != ".wav" or Path(name).anchor:
            raise ValueError("Use relative WAV paths.")
        source = (recipe.parent / name).resolve()
        if not source.is_relative_to(recipe.parent.resolve()):
            raise ValueError("Keep layer WAVs under the recipe directory.")
        try:
            stem = read_wav(source.read_bytes())
        except (OSError, ValueError, EOFError, wave.Error):
            raise ValueError(f"Layer {index} needs a readable local PCM16 WAV. Check its relative path.") from None
        if stem.channels != 1:
            raise ValueError(f"Layer {index} needs a mono PCM16 WAV.")
        db, speed = float(layer.get("gain_db", 0)), float(layer.get("speed", 1))
        delay, offset = float(layer.get("delay", 0)), float(layer.get("offset", 0))
        if not (-96 <= db <= 12 and .5 <= speed <= 2 and 0 <= delay < len(mix)/rate
                and 0 <= offset < stem.frames/stem.hz):
            raise ValueError("Check layer speed, gain, delay or source offset.")
        gain = 10 ** (db / 20) / 32768
        step = pitch * speed * stem.hz / rate
        first = round(delay * rate)
        for i in range(first, len(mix)):
            pos = offset * stem.hz + (i - first) * step
            j = int(pos)
            if j >= stem.frames - 1:
                break
            mix[i] += gain * (stem.samples[j] + (pos - j) * (stem.samples[j+1] - stem.samples[j]))


def effect(preset, layers, seconds, pitch, seed):
    rate = 48000
    if not .05 <= seconds <= 8 or not .5 <= pitch <= 2:
        raise ValueError("Choose 0.05-8 seconds and a pitch multiplier of 0.5-2.")
    mix = [0.] * round(rate * seconds)
    if layers:
        layer_audio(mix, layers, rate, pitch)
    else:
        rng = random.Random(seed)
        phase = filtered = 0.
        for i in range(len(mix)):
            t = i / rate
            u = t / seconds
            noise = rng.uniform(-1, 1)
            if preset in ("impact", "click"):
                base = 68 if preset == "impact" else 940
                phase += math.tau * base * pitch * (1 + 2.8 * math.exp(-32*u)) / rate
                mix[i] = .62 * math.sin(phase) * math.exp(-8*u) + .55 * noise * math.exp(-38*u)
            else:
                swell = math.sin(math.pi * u) ** 3
                cutoff = 210 + 3300 * swell if preset == "whoosh" else 7600
                filtered += (1 - math.exp(-math.tau * cutoff * pitch / rate)) * (noise - filtered)
                mix[i] = filtered * (swell if preset == "whoosh" else math.exp(-3*u))
    # Fade only one-shot edges. Keep music boundaries and relative layer levels intact.
    for i in range(min(480, len(mix) // 4)):
        mix[i] *= min(1, i / 24)
        mix[-1-i] *= i / 480
    peak = max(map(abs, mix))
    if peak < .0001:
        raise ValueError("Silent effect. Check layer timing.")
    gain = min(1, .93 / peak)
    return Clip(rate, 1, array("h", (round(s * gain * 32767) for s in mix)))
