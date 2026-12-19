"""Check UI slice digests, stable texture dimensions and per-use rendered sizes."""
import sys
from verify_frames import image, load, main, number


def size(pair, pixels=False):
    if not (isinstance(pair, list) and len(pair) == 2 and all(
            number(x) and x > 0 and (not pixels or type(x) is int) for x in pair)):
        raise ValueError(f"invalid size {pair}")
    return pair


def verify(plan_path, actual_path):
    plan, actual = load(plan_path), load(actual_path)
    if plan.keys() != actual.keys():
        raise ValueError("texture manifest mismatch")
    failed = pending = False
    for name, spec in plan.items():
        got = actual[name]
        dims, digest = image(plan_path.parent / spec["png"])
        if list(dims) != size(spec["pixels"], True) or digest != spec["sha256"].lower():
            raise ValueError(f"{name}: source changed")
        if spec.get("excluded"):
            if got or spec.get("uses") or not spec["excluded"].strip():
                raise ValueError(f"{name}: excluded texture has measurements or no reason")
            print("SKIP", name, spec["excluded"])
            continue
        if (not spec["texture"].startswith("/") or got["texture"] != spec["texture"]
                or not spec["uses"] or spec["uses"].keys() != got["uses"].keys()):
            raise ValueError(f"{name}: texture path or use mismatch")
        if got.get("first") is not None:
            size(got["first"], True)
        if got.get("loaded") is None:
            print("PENDING", name, "stable texture read")
            pending = True
        elif size(got["loaded"], True) != list(dims):
            print("FIX", name, "loaded", got["loaded"], "expected", dims)
            failed = True
        for key, use in spec["uses"].items():
            result = got["uses"][key]
            mode = use.get("mode", "uniform")
            if (mode not in ("uniform", "clip", "nine-slice", "tile", "intentional")
                    or (mode != "uniform" and not use.get("reason", "").strip())):
                raise ValueError(f"{name}/{key}: invalid mode or missing reason")
            w, h = size(use["sample"]) if mode in ("nine-slice", "tile") else dims
            target = size(use["target"])
            if result.get("evidence"):
                image(actual_path.parent / result["evidence"])
            else:
                print("PENDING", name, key, "capture")
                pending = True
            for stage in ("layout", "render"):
                if result.get(stage) is None:
                    print("PENDING", name, key, stage)
                    pending = True
                    continue
                x, y = size(result[stage])
                # Allow one unit of independent rounding on each axis.
                stretched = mode != "intentional" and abs(x*h - y*w) > w+h
                if stretched or max(abs(x-target[0]), abs(y-target[1])) > 2:
                    print("FIX", name, key, stage, [x, y], "expected", target, "stretched", stretched)
                    failed = True
    return 1 if failed else 2 if pending else 0


if __name__ == "__main__":
    sys.exit(main(verify, __doc__))
