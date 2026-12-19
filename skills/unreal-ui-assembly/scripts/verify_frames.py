"""Check measured UI landmarks and visual reviews against approved PNGs."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys
import zlib


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate JSON key")
    return obj


def load(path):
    obj = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(obj, dict) or not obj:
        raise ValueError(f"expected a nonempty object in {path}")
    return obj


def image(path):
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        raise ValueError(f"expected PNG: {path}")
    size = struct.unpack_from(">II", data, 16)
    offset = 8
    has_pixels = False
    while offset + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        if end + 4 > len(data) or zlib.crc32(data[offset+4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError(f"damaged PNG chunk: {path}")
        offset = end + 4
        if kind == b"IDAT" and length:
            has_pixels = True
        if kind == b"IEND":
            if length == 0 and offset == len(data) and has_pixels and min(size) > 0:
                return size, sha256(data).hexdigest()
            break
    raise ValueError(f"incomplete PNG: {path}")


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def rectangle(box, size):
    if not (isinstance(box, list) and len(box) == 4 and all(map(number, box))
            and all(0 <= x and w > 0 and x + w <= limit
                    for x, w, limit in zip(box[:2], box[2:], size))):
        raise ValueError(f"invalid visible bounds {box} for {size}")
    return box


def verify(plan_path, actual_path):
    plan, actual = load(plan_path), load(actual_path)
    if plan.keys() != actual.keys():
        raise ValueError(f"state mismatch: {sorted(plan.keys() ^ actual.keys())}")
    seen = set()
    passed = True
    for name, spec in plan.items():
        got = actual[name]
        size, ref = image(plan_path.parent / spec["reference"])
        shot_size, shot = image(actual_path.parent / got["candidate"])
        if ref == shot or seen.intersection((ref, shot)):
            raise ValueError(f"{name}: duplicate evidence needs independent review")
        seen.update((ref, shot))
        if (ref != spec["sha256"].lower() or shot != got["reviewedSha256"].lower()
                or size != shot_size or not spec["state"].strip() or spec["state"] != got["state"]):
            raise ValueError(f"{name}: changed file, stale review, size or state mismatch")
        tol = spec.get("tolerance", 2)
        checks = spec["checks"]
        if (not number(tol) or tol < 0 or not spec["boxes"] or spec["boxes"].keys() != got["boxes"].keys()
                or not isinstance(checks, list) or not checks or len(set(checks)) != len(checks)
                or set(checks) != got["checks"].keys()):
            raise ValueError(f"{name}: invalid tolerance or incomplete measurements")
        for key, expected in spec["boxes"].items():
            measured = rectangle(got["boxes"][key], size)
            delta = [a - b for a, b in zip(measured, rectangle(expected, size))]
            good = max(map(abs, delta)) <= tol
            print("PASS" if good else "FIX", name, key, expected, measured, "delta", delta)
            passed &= good
        failed = [key for key in checks if got["checks"][key] is not True]
        if failed or got["issues"] != []:
            print("FIX", name, "checks", failed, "issues", got["issues"])
            passed = False
    return 0 if passed else 1


def main(check, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("plan", type=Path)
    parser.add_argument("actual", type=Path)
    args = parser.parse_args()
    try:
        return check(args.plan, args.actual)
    except (ValueError, TypeError, AttributeError, OSError, KeyError, OverflowError, struct.error) as exc:
        print(f"Invalid evidence: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(verify, __doc__))
