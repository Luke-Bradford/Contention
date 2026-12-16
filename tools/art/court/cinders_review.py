"""Compare the reimported truck and the stripped film model in the same street."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import subprocess

import numpy as np

from aftermath_review import deliver, luma
from cinder_shape import verify
from junction_clock import ANGLE, BACK, CENTRE, HERE, LENS, VIEWS
from shear_review import stage_still

CUTS = ("earlier", "film", "revised")
ANGLES = ("side", "street")
FILES = {f"{a}_{cut}{h}.webp" for h in VIEWS for a in ANGLES for cut in CUTS}


def page(pins):
    if set(pins) != FILES or any(
        not re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()
    ):
        raise ValueError("Incomplete comparison")
    parent = (HERE / "aftermath.html").read_text(encoding="utf8")
    style = parent.split("<style>")[1].split("</style>")[0].strip()
    template = (HERE / "cinders.html").read_text(encoding="utf8")
    return (
        template.replace("__STYLE__", style)
        .replace("__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":")))
        .encode("utf8")
    )


def frame(ff, src, out, write):
    data = subprocess.check_output(
        [
            ff,
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            src,
            "-frames:v",
            "1",
            "-threads",
            "1",
            "-c:v",
            "libwebp",
            "-quality",
            "92",
            "-f",
            "webp",
            "pipe:1",
        ],
        timeout=45,
    )
    if write:
        stage_still(out, data)
    if out.is_symlink() or out.read_bytes() != data or len(data) > 520000:
        raise ValueError("Wrong cover")
    return luma(out)


def camera(rec, h, angle):
    cab = (504.25, 564.1, 11.897)
    target, az = (cab, 0.36) if angle == "side" else (CENTRE, ANGLE)
    delta = np.array([np.cos(az) * BACK[h], np.sin(az) * BACK[h], h])
    eye = np.array(target) + delta
    axis = delta / np.linalg.norm(delta)
    right = np.array([-np.sin(az), np.cos(az), 0])
    expected = np.eye(4)
    expected[:3] = np.column_stack((right, np.cross(axis, right), axis, eye))
    if (
        rec["height"] != h
        or not abs(rec["lens"] - LENS) < 1e-5
        or not np.allclose(rec["matrix"], expected, atol=0.0001, rtol=0)
        or set(rec["loose"]) != {"Break door", "Break arch", "Break mirror"}
    ):
        raise ValueError("Camera or detached panel drift")
    x, y, z = (np.array(cab) - eye) @ expected[:3, :3]
    return np.rint(
        [640 - 1280 * LENS * x / (36 * z), 360 + 1280 * LENS * y / (36 * z)]
    ).astype(int)


def local(change, grey, x, y, h):
    centre = 160 if h == 40 else 56
    if change.shape != (720, 1280) or grey.shape != change.shape:
        raise ValueError("Wrong frame")
    box = np.s_[y - centre : y + centre, x - centre : x + centre]
    count = np.count_nonzero(change[box])
    if (
        count < (900 if h == 40 else 90)
        or count != np.count_nonzero(change)
        or np.mean(grey[change]) < 3
    ):
        raise ValueError("Missing truck change or moved background")
    return count


def release(root, ff, publish):
    verify(root / "Kit")
    light = root / "light"
    if not publish:
        light.mkdir(exist_ok=True)
    if light.is_symlink() or light.resolve(strict=True) != light:
        raise ValueError("Linked previews")
    frozen = None
    for h in VIEWS:
        src = root / f"view{h}"
        for view in ANGLES:
            rec = json.loads((src / (view + ".json")).read_bytes())
            x, y = camera(rec, h, view)
            still = [rec[k] for k in ("loose", "sun", "points")]
            if frozen is not None and still != frozen:
                raise ValueError("Lighting or debris changed")
            frozen = still
            depth = {}
            grey = {}
            for cut in CUTS:
                key = view + "_" + cut
                depth[cut] = np.load(src / ("z" + key + ".npy"), allow_pickle=False)
                if not np.isfinite(depth[cut]).all() or depth[cut].min() <= 0:
                    raise ValueError("Invalid z")
                grey[cut] = frame(
                    ff, src / (key + ".png"), light / f"{key}{h}.webp", not publish
                )
            for cut in ("earlier", "film"):
                diff = np.abs(depth[cut] - depth["revised"]) > 0.025
                n = local(diff, np.abs(grey[cut] - grey["revised"]), x, y, h)
                print(h, view, cut, n, "depth changes")
    pins = {
        name: sha256((light / name).read_bytes()).hexdigest() for name in sorted(FILES)
    }
    deliver(root, publish, pins, page(pins), "Cinders", FILES)


if __name__ == "__main__":
    mode, path, fire, ff = sys.argv[1:]
    if mode not in ("verify", "publish"):
        raise ValueError("Review action")
    sys.path.append(str(Path(fire).resolve(strict=True)))
    release(
        Path(path).resolve(strict=True),
        Path(ff).resolve(strict=True),
        mode == "publish",
    )
