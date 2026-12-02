"""Verify the published UE capture against the original frame index and engine events."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, gettempdir

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ue_mcp_capture import CaptureError, check_expected_events, encode_frames, extended_path, verify_video


def verify(args):
    directory = ROOT / 'docs/validation/agent-capture'
    summary = json.loads((directory / 'summary.json').read_text(encoding='utf-8'))
    video = summary['video']
    for item in [video, *video['keyframes'], summary['timeline'], summary['frameSequence'],
                 summary['editorCapture'], summary['pieScreenshot']]:
        assert sha256((directory / item['file']).read_bytes()).hexdigest() == item['sha256'], item['file']
    samples = json.loads((directory / summary['frameSequence']['file']).read_text(encoding='utf-8'))
    events = json.loads((directory / summary['timeline']['file']).read_text(encoding='utf-8'))
    assert all(summary['runId'] in row['message'] for row in events['markers'])
    assert any(sample['sha256'] == summary['pieScreenshot']['sha256'] for sample in samples)
    check_expected_events(events['events'], summary['logAssertions'])
    try:
        check_expected_events(events['events'], [{'category':'LogDrawbridge','contains':'unknown-state-for-negative-test'}])
    except CaptureError as exc:
        assert exc.code == 'expected_log_event_missing'
    else:
        raise AssertionError('Missing gameplay event passed verification.')
    with TemporaryDirectory(dir=extended_path(gettempdir())) as temp:
        decoded = verify_video(args, Path(temp), directory / video['file'], samples)
        # Run the real encoder as well. Decoding the published video never opens an ffconcat manifest.
        short = Path(temp) / "video test"
        long = short
        while len(str(long)) < 275:
            long = long / "项目视口 captures"
        for target in (short, long):
            run = extended_path(target)
            (run / 'frames').mkdir(parents=True)
            test_frames = []
            for index, (name, timestamp) in enumerate(zip(('first','middle','last'), (0.0, 0.247, 0.613))):
                relative = f'frames/{index:05}.png'
                (run / relative).write_bytes((directory / (name+'.png')).read_bytes())
                test_frames.append({'file':relative, 'requestSeconds':timestamp})
            clip = encode_frames(args, run, test_frames)
            assert clip['frames'] == 3 and clip['maxFrameTimingErrorSeconds'] <= 0.002
            assert clip['scenePixelChangesObserved'] and (run / clip['file']).stat().st_size > 0
    for field in ('frames','width','height','codec','durationSeconds','maxFrameTimingErrorSeconds','keyframes'):
        assert decoded[field] == video[field], field
    print(f"CAPTURE_EVIDENCE_OK {decoded['frames']} frames, {len(events['events'])} gameplay events")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffprobe', required=True)
    parser.add_argument('--ffmpeg', required=True)
    verify(parser.parse_args())
