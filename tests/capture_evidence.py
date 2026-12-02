"""Verify the published UE capture against the original frame index and engine events."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ue_mcp_capture import CaptureError, check_expected_events, verify_video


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
    with TemporaryDirectory() as temp:
        decoded = verify_video(args, Path(temp), directory / video['file'], samples)
    for field in ('frames','width','height','codec','durationSeconds','maxFrameTimingErrorSeconds','keyframes'):
        assert decoded[field] == video[field], field
    print(f"CAPTURE_EVIDENCE_OK {decoded['frames']} frames, {len(events['events'])} gameplay events")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffprobe', required=True)
    parser.add_argument('--ffmpeg', required=True)
    verify(parser.parse_args())
