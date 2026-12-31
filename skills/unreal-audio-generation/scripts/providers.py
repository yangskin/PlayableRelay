"""Request contracts and one-shot transport for Qwen speech and TokenHub music."""
import base64
import http.client
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit


CONFIG = Path(__file__).resolve().parents[1] / "config.local.json"
DEFAULTS = {"qwen_api_key": "", "qwen_region": "cn-beijing", "tokenhub_api_key": ""}
QWEN_HOSTS = {
    "cn-beijing": "cn-beijing.maas.qianwenaiapi.com",
    "ap-southeast-1": "ap-southeast-1.maas.qianwenaiapi.com",
    "legacy": "maas.qianwenaiapi.com",
}
MUSIC_MODELS = ("minimax-music-v3.0", "minimax-music-v2.6")
VOICE_MODELS = ("qwen-audio-4-tts", "qwen-audio-3.1-tts-next", "qwen-audio-3.1-tts-plus")
MEDIA_HOSTS = {
    "qwen": (".aliyuncs.com", ".qianwenaiapi.com"),
    "tokenhub": (".myqcloud.com", ".tencentmaas.com", ".tencentcos.cn",
                 ".minimax.io", ".minimax.chat", ".minimaxi.com"),
}
LIMIT = 64 * 1024 * 1024


class ProviderError(ValueError):
    """Safe diagnostic, without account details, response bodies or signed links."""


def init_config():
    if not CONFIG.exists():
        with CONFIG.open("x", encoding="utf-8") as stream:
            json.dump(DEFAULTS, stream, indent=2)
    return {"edit_locally": str(CONFIG)}


def config():
    if not CONFIG.exists():
        return DEFAULTS.copy()
    try:
        data = json.loads(CONFIG.read_text("utf-8-sig"))
        if not isinstance(data, dict) or any(not isinstance(v, str) for v in data.values()):
            raise ValueError()
        result = DEFAULTS | data
        if result["qwen_region"] not in QWEN_HOSTS:
            raise ValueError()
        for field in ("qwen_api_key", "tokenhub_api_key"):
            value = result[field].strip()
            if value and not re.fullmatch(r"[!-~]+", value):
                raise ValueError()
            result[field] = value
        return result
    except (OSError, ValueError, RecursionError):
        raise ValueError("Check config.local.json locally. Use UTF-8 JSON, a supported region and valid keys.") from None


def speech(model, text, voice, direction, language, rate, seed):
    if model not in VOICE_MODELS or not text.strip() or not .5 <= rate <= 2 or not 0 <= seed <= 65535:
        raise ValueError("Check speech model, non-empty line, rate (0.5-2) and seed (0-65535).")
    params = dict(format="wav", sample_rate=48000, rate=rate, seed=seed)
    if model == VOICE_MODELS[1]:
        if voice or language:
            raise ValueError("Next takes a text prompt. Omit voice and language.")
        prompt = (direction or "A speaker says clearly") + ' "' + text + '"'
        if len(prompt) > 3000:
            raise ValueError("Split the Next text prompt into shorter takes.")
        params.update(text_prompt=prompt, channels=1)
    else:
        if model == VOICE_MODELS[0]:
            voice = voice or "longanlingxi_v4"
            units = sum(2 if unicodedata.name(c, "").startswith(("CJK UNIFIED", "CJK COMPATIBILITY IDEOGRAPH"))
                        else 1 for c in direction)
            if units > 100:
                raise ValueError("Shorten the v4 direction to 100 units. Han characters count twice.")
            if language:
                if not re.fullmatch(r"[a-zA-Z-]{2,20}", language):
                    raise ValueError("Provide one supported language code.")
                params["language_hints"] = [language]
        elif language or not voice or voice.endswith("_v4"):
            raise ValueError("Plus requires a compatible voice ID. Omit language.")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", voice):
            raise ValueError("Provide a compatible Qwen voice ID.")
        params.update(text=text, voice=voice)
        if direction:
            params["instruction"] = direction
    return {"model": model, "input": params}


def music(model, prompt, lyrics, auto):
    if model not in MUSIC_MODELS or len(prompt) > 2000 or (lyrics is None and not prompt.strip()):
        raise ValueError("Check MiniMax model and prompt (1-2000 characters unless providing lyrics).")
    body = dict(model=model, output_format="url",
                audio_setting=dict(format="mp3", sample_rate=44100, bitrate=256000))
    if prompt.strip():
        body["prompt"] = prompt
    if lyrics is not None:
        if auto or not lyrics.strip() or len(lyrics) > 3500:
            raise ValueError("Choose either 1-3500 characters of lyrics or automatic lyrics.")
        body["lyrics"] = lyrics
    elif auto:
        body["lyrics_optimizer"] = True
    else:
        body["is_instrumental"] = True
    return body


def request(host, path, data=None, key=None):
    # Separate connections. No redirects or automatic resubmission on ambiguous failures.
    posting = data is not None
    operation = "Generation" if posting else "Download"
    conn = http.client.HTTPSConnection(host, timeout=360 if posting else 120)
    try:
        if posting:
            conn.request("POST", path, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        else:
            conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            raise ProviderError(f"{operation} HTTP {response.status}. Check access and usage.")
        raw = response.read(LIMIT + 1)
        if not raw or len(raw) > LIMIT or response.length:
            raise ProviderError(f"{operation} returned incomplete or oversized data.")
        return raw
    except (http.client.HTTPException, OSError, UnicodeError):
        raise ProviderError(f"{operation} failed. Check usage before any new submission.") from None
    finally:
        conn.close()


def download(provider, url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if (parts.scheme not in ("https", "http") or parts.username is not None or
                parts.port not in (None, 443) or parts.fragment or not parts.path.startswith("/") or
                not re.fullmatch(r"[A-Za-z0-9.-]+", host) or not host.endswith(MEDIA_HOSTS[provider])):
            raise ValueError()
    except (ValueError, TypeError):
        raise ProviderError("Unrecognized media URL. Review the provider contract.") from None
    # Some speech links specify HTTP. Always use HTTPS, including for those links.
    return request(host, parts.path + ("?" + parts.query if parts.query else ""))


def decode(provider, raw):
    try:
        result = json.loads(raw)
        if provider == "qwen":
            output = result["output"]
            audio = output["audio"]
            if output["finish_reason"] != "stop" or not isinstance(audio["url"], str):
                raise ValueError()
            duration = float(audio["duration"]) if audio.get("duration") is not None else None
            return download(provider, audio["url"]), duration
        code = result["base_resp"]["status_code"]
        if type(code) is not int:
            raise ValueError()
        if code:
            raise ProviderError(f"TokenHub status {code}. Check model access and request parameters.")
        if result["data"]["status"] != 2:
            raise ProviderError("TokenHub generation incomplete. Check usage.")
        content = result["data"].get("audio") or result["data"]["audio_url"]
        if not isinstance(content, str) or not content:
            raise ValueError()
        if content.startswith("https://"):
            clip = download(provider, content)
        elif re.fullmatch(r"[0-9a-fA-F]+", content):
            clip = bytes.fromhex(content)
        else:
            clip = base64.b64decode(content, validate=True)
        # An ID3 tag by itself can survive a truncated transfer. Require audio after it.
        start = 0
        if clip.startswith(b"ID3"):
            if len(clip) < 10 or any(b > 127 for b in clip[6:10]):
                raise ValueError()
            start = 10 + sum(b << shift for b, shift in zip(clip[6:10], (21, 14, 7, 0)))
            if clip[3] == 4 and clip[5] & 16:
                start += 10
        # MPEG sync bits and Layer III, independent of the MPEG version and CRC bit.
        if len(clip) < start + 4 or clip[start] != 0xff or (clip[start + 1] & 0xe6) != 0xe2:
            raise ProviderError("Expected MP3 audio after the metadata. Check the saved response.")
        return clip, None
    except ProviderError:
        raise
    except (KeyError, TypeError, RecursionError, OverflowError, ValueError):
        raise ValueError("No completed audio. Check model access, usage and the saved response.") from None


def protect(raw, decrypt=False):
    """Windows current-user DPAPI. The recovery file contains no request headers."""
    import ctypes as ct
    from ctypes import wintypes

    class Blob(ct.Structure):
        _fields_ = [("size", wintypes.DWORD), ("ptr", ct.c_void_p)]

    buf = ct.create_string_buffer(raw)
    src, dest = Blob(len(raw), ct.addressof(buf)), Blob()
    library = ct.WinDLL("crypt32", use_last_error=True)
    function = library.CryptUnprotectData if decrypt else library.CryptProtectData
    if not function(ct.byref(src), None, None, None, None, 1, ct.byref(dest)):
        raise ValueError("Cannot access recovery data. Check the original Windows account.")
    try:
        return ct.string_at(dest.ptr, dest.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.ptr))


def submit(provider, settings, body, folder):
    key = settings[provider + "_api_key"]
    if not key:
        raise ValueError(f"Set {provider}_api_key in config.local.json locally. No request sent.")
    if os.name != "nt":
        raise ValueError("Cloud submission requires Windows for encrypted recovery.")
    if provider == "qwen":
        host = QWEN_HOSTS[settings["qwen_region"]]
        path = "/api/v1/services/audio/tts/SpeechSynthesizer"
    else:
        host, path = "tokenhub.tencentmaas.com", "/v1/wand/minimax-music/generation"
    # Check DPAPI before spending quota on this machine.
    protect(b"recovery preflight")
    folder.mkdir(parents=True, exist_ok=False)
    raw = request(host, path, body, key)
    with (folder / (provider + ".dpapi")).open("xb") as stream:
        stream.write(protect(raw))
    return raw
