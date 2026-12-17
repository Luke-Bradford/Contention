"""Check the final encode, both stereo channels, motion and matched review frames."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

from aftermath_review import deliver
from cooling_audio import read
from cooling_clock import END, LAST, REGIONS, STEPS, TIMES
from junction_clock import HERE, trace, VIEWS, COUNT
from junction_review import decode_movie, local_change, screen
from shear_review import stage_still
from vale_take_review import fire_area

STILLS = {"burning": 326, "cold": LAST}
FILES = {f"{h}_{key}.webp" for key in STILLS for h in VIEWS} | {"40.mp4", "150.mp4"}


def page(pins):
    if set(pins) != FILES or any(
        not re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()
    ):
        raise ValueError("Invalid review")
    parent = (HERE / "aftermath.html").read_text(encoding="utf8")
    content = (HERE / "cooling.html").read_text(encoding="utf8")
    for key, value in (
        ("__STYLE__", parent.split("<style>")[1].split("</style>")[0].strip()),
        ("__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":"))),
    ):
        if content.count(key) != 1:
            raise ValueError(key)
        content = content.replace(key, value)
    return content.encode("utf8")


def stills(folder, ff, h, write):
    for key, f in STILLS.items():
        dest = folder / f"{h}_{key}.webp"
        data = subprocess.check_output(
            [
                ff,
                "-nostdin",
                "-v",
                "error",
                "-threads",
                "2",
                "-i",
                folder / f"{h}.mp4",
                "-vf",
                f"select=eq(n\\,{f})",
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
            timeout=90,
        )
        if not data.startswith(b"RIFF") or not 5000 < len(data) < 500000:
            raise ValueError("Preview size or type")
        if write:
            stage_still(dest, data)
        if dest.read_bytes() != data:
            raise ValueError("Preview differs from movie")


def coverage(rows):
    if [row[0] for row in rows] != list(range(234, END)):
        raise ValueError("Gaps in tail coverage")
    v = np.array(rows)
    if (
        v.shape != (END - 234, 3)
        or v.dtype.kind != "i"
        or v.min() < 0
        or np.any(v[v[:, 0] >= LAST, 1:])
    ):
        raise ValueError("Invalid coverage")
    lit = v[(v[:, 0] >= COUNT) & (v[:, 0] < 400), 1:]
    if not lit.min() or not np.any(v[(v[:, 0] > 418) & (v[:, 0] < 456), 2]):
        raise ValueError("Flame or residual smoke missing")
    return dict(
        peak_gathers=int(v[:, 1].max()),
        peak_smoke_pixels_with_overlap=int(v[:, 2].max()),
        last_smoke_frame=int(v[v[:, 2] > 0, 0][-1]),
    )


def cab_window(height, width, cy, cx, r):
    if r <= 0 or not (r <= cy <= height - r and r <= cx <= width - r):
        raise ValueError("Cab window outside rendered frame")
    return np.s_[:COUNT, cy - r : cy + r, cx - r : cx + r]


def audit(root, h, ff):
    folder = root / "light"
    counts = json.loads((root / f"truck{h}/counts.json").read_bytes())
    sizes = [counts[str(i)] for i in STEPS]
    if (
        len(sizes) != len(TIMES)
        or min(sizes) < 1
        or max(np.diff(sizes)) > 0
        or sizes[-1] >= 0.4 * sizes[0]
    ):
        raise ValueError("Missing or reversed fabric loss")
    path = folder / f"{h}.mp4"
    pcm = read(root / f"{h}.wav")
    pixels, corr = decode_movie(path, ff, pcm, END)
    changes = [
        local_change(pixels, e[beat], e[pos], h)
        for e in trace()
        for beat, pos in (("departure", "from_m"), ("contact", "to_m"))
    ]
    if not changes or min(changes) < 42:
        raise ValueError(f"Missing transient {changes}")
    x, y, w, d = REGIONS[h]
    w -= w % 2
    d -= d % 2
    crop = f"crop={w}:{d}:{x}:{y}"
    data = subprocess.check_output(
        [
            ff,
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-threads",
            "2",
            "-i",
            path,
            "-map",
            "0:v",
            "-vf",
            crop,
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    rgb = np.frombuffer(data, "u1").reshape(END, d, w, 3)
    tx, ty = screen(trace()[-1]["to_m"], h)
    cy, cx, r = 4 * ty - y, 4 * tx - x, 32 if h == 40 else 12
    cut = rgb[cab_window(d, w, cy, cx, r)]
    onset, _ = fire_area(cut)
    red, green, blue = np.moveaxis(rgb.astype("i2"), -1, 0)
    hot = ((red > 159) & (red - green > 38) & (red - blue > 90)).sum((1, 2))
    if np.median(hot[304:353]) < (180 if h == 40 else 12) or hot[LAST:].max() > 2:
        raise ValueError(f"Burning or cold state {hot[326]}, {hot[LAST]}")
    # Same area of the bed before spread and after the plume departs.
    a, b, c, e = (90, 154, 116, 34) if h == 40 else (51, 65, 31, 11)
    bed = rgb[:, b : b + e, a : a + c].astype("f")
    loss = float(bed[264:274].mean() - bed[LAST:].mean())
    if loss < 19:
        raise ValueError(f"Missing darkening of the bed at {h} m, {loss}")
    cost = coverage(json.loads((root / f"cost{h}.json").read_bytes()))
    print(
        h,
        "weakest transient",
        min(changes),
        "ignition",
        onset,
        "warm pixels",
        hot[326],
        hot[LAST],
        "bed loss",
        round(loss, 2),
        "audio",
        np.round(corr, 4),
        cost,
        flush=True,
    )
    return cost


def release(root, ff, publish):
    folder = root / "light"
    cost = {}
    for h in VIEWS:
        cost[str(h)] = audit(root, h, ff)
        stills(folder, ff, h, not publish)
    if not publish:
        (root / "budget.json").write_text(
            json.dumps(cost, indent=2) + "\n", encoding="utf8"
        )
    elif cost != json.loads((HERE / "cooling_cost.json").read_bytes()):
        raise ValueError("Budget mismatch")
    pins = {f: sha256((folder / f).read_bytes()).hexdigest() for f in sorted(FILES)}
    deliver(root, publish, pins, page(pins), "Cooling", FILES)


if __name__ == "__main__":
    action, root, support, ff = sys.argv[1:]
    sys.path.append(str(Path(support).resolve(strict=True)))
    if action not in ("verify", "publish"):
        raise ValueError(action)
    release(
        Path(root).resolve(strict=True),
        Path(ff).resolve(strict=True),
        action == "publish",
    )
