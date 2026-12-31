"""Offline audio contracts. Test only generated fixtures, simulated HTTP and fake local keys."""
import argparse
from array import array
import contextlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/unreal-audio-generation'
sys.dont_write_bytecode = True
sys.path[:0] = [str(SKILL / 'scripts'), str(ROOT / 'tools')]
import audio
from audio import providers as api, pcm
from package import release_files


def run(*args):
    return audio.run(audio.parse(args))


class Http:
    """A queue with no network path, including when a test would accidentally retry."""
    def __init__(self):
        self.calls, self.answers = [], []

    def __call__(self, host, timeout):
        self.host = host
        return self

    def request(self, method, path, data=None, headers=None):
        self.calls.append((self.host, method, path, json.loads(data) if data else None, headers))

    def getresponse(self):
        self.status, self.body = self.answers.pop(0)
        self.length = None
        if isinstance(self.body, Exception):
            raise self.body
        return self

    def read(self, limit):
        return self.body[:limit]

    def close(self):
        pass


class Audio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.enterContext(contextlib.chdir(self.base))
        (self.base / "Neutral.uproject").write_text('{}')
        self.output = self.base / 'Saved/Reviews/UnrealAudio'
        self.config = self.base / 'config.local.json'
        self.enterContext(patch.object(api, 'CONFIG', self.config))
        self.enterContext(patch.object(audio.shutil, 'which', return_value=None))
        self.http = Http()
        self.enterContext(patch.object(api.http.client, 'HTTPSConnection', self.http))
        self.wav = pcm.effect("click", None, .1, 1, 24).wav()
        self.voice = json.dumps({"output": {"finish_reason": "stop", "audio": {
            "url": "http://example.oss-cn-beijing.aliyuncs.com/t.wav?secret=signed", "duration": .1}}}).encode()

    def configure(self):
        self.config.write_text(json.dumps(dict(qwen_api_key="privateVoice", tokenhub_api_key="privateMusic")))

    def test_distribution(self):
        # Simulate a configured checkout even in clean CI, without opening any local secrets.
        checkout = self.base / 'source'
        for name in ('seed-files.txt', 'examples/snake-3d/files.txt', 'examples/drawbridge/files.txt',
                     'skills/unreal-audio-generation/scripts/audio.py'):
            path = checkout / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        for case in ('agent-capture', 'asset-visual-mcp'):
            (checkout / 'docs/validation' / case).mkdir(parents=True)
        private = ('config.local.json', 'config.local.json.bak', '.config.local.json.swp')
        for name in (*private, 'response.dpapi'):
            (checkout / 'skills/unreal-audio-generation' / name).touch()
        names = {p for p in release_files(checkout) if p.startswith('skills/unreal-audio-generation/')}
        self.assertEqual(names, {'skills/unreal-audio-generation/.gitignore',
                                 'skills/unreal-audio-generation/scripts/audio.py'})
        folder = self.base / '.agents/skills/unreal-audio-generation'
        folder.mkdir(parents=True)
        (folder / '.gitignore').write_bytes((SKILL / '.gitignore').read_bytes())
        subprocess.run(['git', 'init', '-q'], check=True)
        for name in private:
            subprocess.run(['git', 'check-ignore', '-q', '--', str(folder / name)], check=True)

    def test_local_configuration_and_preview(self):
        self.assertFalse(run("doctor")["qwen_configured"])
        run('init')
        self.assertEqual(json.loads(self.config.read_bytes()), api.DEFAULTS)
        self.configure()
        run('init')
        self.assertTrue(run("doctor")["tokenhub_configured"])
        self.assertNotIn("private", str(run('doctor')))
        with self.assertRaisesRegex(ValueError, "cannot be sent"):
            run('voice', '--name', 'NoUpload', '--text-file', str(self.config), '--submit')
        for args in (("voice", "--text", "Hold"), ("music", "--prompt", "Harbor")):
            result = run(*args, "--name", "Trial")
            self.assertTrue(result["preview"] and result["configured"])
            self.assertNotIn("private", str(result))
        self.config.write_text('{"qwen_api_key":"privateTest"')
        with self.assertRaises(ValueError) as error:
            run("doctor")
        self.assertNotIn('private', str(error.exception))
        self.config.unlink()
        with self.assertRaisesRegex(ValueError, "No request sent"):
            run("voice", "--text", "Hold", "--name", "Absent", "--submit")
        self.assertFalse(self.http.calls or self.output.exists())

    def test_model_contracts(self):
        def voice(i, name=None, direction="", language=None):
            return api.speech(api.VOICE_MODELS[i], "Line", name, direction, language, 1, 24)['input']
        self.assertEqual(voice(0, language="en")['language_hints'], ['en'])
        self.assertEqual(voice(0)['voice'], 'longanlingxi_v4')
        self.assertIn('Line', voice(1)['text_prompt'])
        self.assertEqual(voice(2, "voice-id")['voice'], "voice-id")
        for args in ((0, None, "\u4e2d"*51), (1, "unknown"), (2, None), (1, None, "a"*3000)):
            with self.assertRaises(ValueError):
                voice(*args)
        model = api.MUSIC_MODELS[1]
        self.assertTrue(api.music(model, "A", None, True)["lyrics_optimizer"])
        self.assertEqual(api.music(model, "", "Lines", False)["lyrics"], "Lines")
        for args in (("", None, False), ("a"*2001, None, False), ("A", "B", True), ("", "x"*3501, False)):
            with self.assertRaises(ValueError):
                api.music(model, *args)

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI')
    def test_voice_download_recovery(self):
        self.configure()
        self.http.answers = [(200, self.voice), (503, b"private error"), (200, self.wav)]
        with self.assertRaisesRegex(ValueError, "Download HTTP 503") as error:
            run("voice", "--name", "Pickup", "--text", "Wait", "--submit")
        self.assertNotIn('signed', str(error.exception))
        receipt = self.output / 'Pickup/qwen.dpapi'
        self.assertNotIn(b"signed", receipt.read_bytes())
        self.config.unlink()
        self.assertEqual(run("recover", "--name", "Pickup")["frames"], 4800)
        self.assertFalse(receipt.exists())
        self.assertEqual([c[1] for c in self.http.calls], ['POST', 'GET', 'GET'])
        host, _, path, body, headers = self.http.calls[0]
        self.assertEqual(host, 'cn-beijing.maas.qianwenaiapi.com')
        self.assertEqual(path, '/api/v1/services/audio/tts/SpeechSynthesizer')
        self.assertEqual(headers['Authorization'], 'Bearer privateVoice')
        self.assertEqual(body['input']['text'], 'Wait')
        self.assertTrue(all(c[-1] is None for c in self.http.calls[1:]))

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI')
    def test_music_and_errors(self):
        self.configure()
        def music(name):
            return run("music", "--name", name, "--prompt", "Sparse", "--submit")
        response = dict(base_resp=dict(status_code=0),
                        data=dict(status=2, audio="https://example.myqcloud.com/test?token=signed"))
        frame = bytes.fromhex("fffb9000") + bytes(413)
        mp3 = b'ID3' + bytes(7) + frame
        self.http.answers = [(200, json.dumps(response).encode()), (200, mp3)]
        self.assertEqual(Path(music("Main")["mp3"]).read_bytes(), mp3)
        post, get = self.http.calls
        self.assertEqual(post[:3], ('tokenhub.tencentmaas.com', 'POST', '/v1/wand/minimax-music/generation'))
        self.assertTrue(post[3]['is_instrumental'])
        self.assertEqual(post[4]['Authorization'], 'Bearer privateMusic')
        self.assertIsNone(get[4])
        with self.assertRaises(ValueError):
            music("Main")
        self.assertEqual(len(self.http.calls), 2)
        for status in (301, 401, 403, 429, 503, 200):
            self.http.answers.append((status, TimeoutError("signed") if status == 200 else b'private'))
            count = len(self.http.calls)
            with self.assertRaises(ValueError) as error:
                music('Take' + str(status))
            self.assertNotRegex(str(error.exception), 'signed|private')
            self.assertEqual(len(self.http.calls), count + 1)
        response['data']['audio'] = frame.hex()
        self.assertEqual(api.decode('tokenhub', json.dumps(response))[0], frame)
        response['data']['audio'] = mp3[:10].hex()
        with self.assertRaises(ValueError):
            api.decode('tokenhub', json.dumps(response))
        response['data']['status'] = 1
        with self.assertRaises(ValueError):
            api.decode('tokenhub', json.dumps(response))

    def test_untrusted_media(self):
        for url in ("https://bucket.myqcloud.com.invalid/a", "https://bad@a.myqcloud.com/a",
                    "https://a.myqcloud.com:90/a", "file:///a", "https://127.0.0.1/b"):
            with self.assertRaises(ValueError):
                api.download('tokenhub', url)
        self.assertFalse(self.http.calls)
        placeholder = bytearray(self.wav)
        struct.pack_into("<I", placeholder, 4, 0x7fffffbf)
        struct.pack_into("<I", placeholder, 40, 0x7fffff9b)
        self.assertEqual(pcm.speech_wav(bytes(placeholder), .1)[0], self.wav)
        with self.assertRaises(ValueError):
            pcm.speech_wav(self.wav, 2)
        with self.assertRaises(ValueError):
            pcm.speech_wav(self.wav[:-2], .1)

    def test_sfx_and_layers(self):
        for preset in pcm.PRESETS:
            info = run("sfx", "--name", preset, "--preset", preset)
            self.assertEqual(info['full_scale_samples'], 0)
            self.assertEqual(info['channels'], 1)
            self.assertEqual(info['hz'], 48000)
            self.assertIsNotNone(info['peak_dbfs'])
        Path('stem.wav').write_bytes(self.wav)
        recipe = Path('layers.json')
        recipe.write_text('[{"file":"stem.wav","delay":0.1},{"file":"stem.wav","delay":0.2,"speed":0.8}]')
        result = run("sfx", "--name", "Composite", "--layers", str(recipe), "--seconds", ".4")
        self.assertEqual(result['frames'], 19200)
        self.assertIsNone(run("inspect", "--input", result['wav'], '--seconds', '.1')['peak_dbfs'])
        with self.assertRaises(ValueError):
            run("sfx", "--name", "Composite", "--preset", "click")
        recipe.write_text('[{"file":"stem.wav"},{"file":"missing.wav"}]')
        with self.assertRaisesRegex(ValueError, 'Layer 2'):
            run("sfx", "--name", "Broken", "--layers", str(recipe))
        self.assertFalse((self.output/'Broken').exists())
        for name in ('CON', 'x/y', '../take'):
            with self.assertRaises(ValueError):
                run('sfx', '--name', name, '--preset', 'click')
        self.assertFalse(self.http.calls)

    def test_timing_and_stereo(self):
        path = Path('stereo.wav')
        path.write_bytes(pcm.Clip(48000, 2, array('h', [1000, 500] * 100000)).wav())
        info = run('prepare', '--name', 'Loop', '--input', str(path), '--start', '.05',
                   '--bars', '1', '--beats-per-bar', '3', '--bpm', '100')
        self.assertEqual(info['frames'], 86400)
        self.assertAlmostEqual(info['left_minus_right_db'], 6.02, places=1)
        self.assertEqual(run('inspect', '--input', info['wav'])['channels'], 2)
        for args in (('--bars', '1'), ('--seconds', 'nan'), ('--start', '3')):
            with self.assertRaises(ValueError):
                run('prepare', '--name', 'Other', '--input', str(path), *args)
        self.assertFalse((self.output/'Other').exists())

    def test_ffmpeg(self):
        if not FFMPEG:
            self.skipTest('Supply --ffmpeg for real local MP3 conversion')
        Path('source.wav').write_bytes(self.wav)
        subprocess.run([FFMPEG, '-v', 'error', '-i', 'source.wav', 'source.mp3'], check=True)
        encoded = Path("source.mp3").read_bytes()
        response = dict(base_resp=dict(status_code=0), data=dict(status=2, audio=encoded.hex()))
        self.assertEqual(api.decode('tokenhub', json.dumps(response))[0], encoded)
        info = run('--ffmpeg', str(FFMPEG), 'prepare', '--input', 'source.mp3', '--name', 'Cut',
                   '--hz', '32000', '--channels', '1', '--seconds', '.08')
        self.assertEqual((info['channels'], info['hz'], info['frames']), (1, 32000, 2560))


FFMPEG = None
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--ffmpeg', type=Path)
    FFMPEG = parser.parse_args().ffmpeg
    unittest.main(argv=[sys.argv[0]], verbosity=2)
