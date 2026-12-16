"""Check the continuous Vale take against the source clock and the matched stills."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image

from junction_clock import VIEWS, SKIES, HERE, trace, HOUSE, COUNT, CAB
from junction_review import audio, inspect, aftermath, screen, SIZE
from vale_take_movie import controls, FILES, STOPS, MOVIES
from vale_take_clock import IGNITION, FALL, validate


def luma(path):
    with Image.open(path) as im:
        if im.size != SIZE or im.format != "WEBP" or getattr(im, "n_frames", 1) != 1:
            raise ValueError("Expected a single matched WebP")
        return np.array(im.convert("L")).reshape(180, 4, 320, 4).mean(axis=(1, 3))


def at(v, point, h, r):
    x, y = screen(point, h)
    if not (r <= y < 180 - r and r <= x < 320 - r):
        raise ValueError("Window outside frame")
    return v[..., y - r : y + r + 1, x - r : x + r + 1]


def verify_timing(frames, earlier, h):
    # Measure changes at the two contacts against the actual earlier cuts.
    events = trace()
    delta = abs(frames - earlier)
    for key in HOUSE[:2]:
        point = next(e["to_m"] for e in events if e["contact"] == key)
        local = at(delta, point, h, 11 if h == 40 else 4)
        peak = float(local[key + 3 : key + 9].mean())
        base = float(local[key - 5 : key].mean())
        print(
            h, key, "local difference before and during", round(base, 2), round(peak, 2)
        )
        if peak < base + 1.5:
            raise ValueError("Missing ground response")
    wall = events[[e["contact"] for e in events].index(HOUSE[-1])]["to_m"]
    roof = at(frames, wall, h, 14 if h == 40 else 5)
    movement = np.mean(abs(np.diff(roof[FALL : FALL + 24], axis=0)))
    if movement < 0.5 or np.mean(abs(roof[-1] - roof[0])) < 3:
        raise ValueError("Unchanged wall")


def fire_area(rgb):
    # A pale canvas highlight survives the 4:1 reduction at 150 m while
    # the orange opening averages into the dark cab. Require a sustained
    # warm area in the actual encoded pixels, distinct from a white flash.
    if rgb.ndim != 4 or rgb.shape[0] != COUNT or rgb.shape[-1] != 3:
        raise ValueError("Cab frames")
    r, g, b = np.moveaxis(rgb.astype(np.int16), -1, 0)
    hot = ((r - b > 74) & (r > 140) & (r > g) & (g > b)).sum(axis=(1, 2))
    fraction = hot[-36:] / (rgb.shape[1] * rgb.shape[2])
    # The fixed region sees one road flash before the cab arrives, then
    # the three local impacts and their one-frame afterglow. Check every
    # other pre-ignition frame, even before the truck enters this region.
    if (HOUSE[0], *CAB) != (44, 128, 145, 161):
        raise ValueError("Recheck the contact flash windows for this clock")
    quiet = np.ones(IGNITION, dtype=bool)
    quiet[HOUSE[0]] = False
    for contact in CAB:
        quiet[contact : contact + 2] = False
    if hot[:IGNITION][quiet].any():
        raise ValueError("Early cab light outside the recorded contact flashes")
    onset = np.flatnonzero(hot[IGNITION : IGNITION + 8] >= 3)
    if (
        not len(onset)
        or np.median(fraction) < 0.04
        or np.count_nonzero(fraction >= 0.01) < 27
    ):
        raise ValueError("Missing or transient cab fire")
    return IGNITION + int(onset[0]), float(np.median(fraction))


def verify_fire(path, ff, h):
    x, y = screen(trace()[-1]["to_m"], h)
    w = 64 if h == 40 else 24
    crop = f"crop={w}:{w}:{4 * x - w // 2}:{4 * y - w // 2}"
    raw = subprocess.check_output(
        [
            ff,
            "-v",
            "error",
            "-xerror",
            "-nostdin",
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
    onset, fraction = fire_area(np.frombuffer(raw, "u1").reshape(COUNT, w, w, 3))
    print(
        h,
        "cab first three warm pixels",
        onset,
        "late median fraction",
        round(fraction, 4),
    )


def verify_sky(dest, h, pixels):
    stills = {}
    for sky in SKIES:
        for key in STOPS:
            value = luma(dest / f"{sky}{h}_{key}.webp")
            stills[sky, key] = value
            if sky == "sun" and key != "cold":
                delta = abs(pixels[key] - value)
                if delta.mean() > 6:
                    raise ValueError("Light or camera mismatch")
        for old, key in (("before", 0), ("fire", 232), ("later", "cold")):
            stills[sky, old] = stills[sky, key]
        aftermath(stills, sky, h)
    if abs(stills["sun", 0] - stills["cloud", 0]).mean() < 2:
        raise ValueError("Missing overcast")
    return stills


def evidence(root, ff):
    from deck_review import read_media

    validate()
    dest = root / "light"
    pins = read_media(dest, FILES)
    old = controls(root)
    if set(old.values()) & set(pins.values()):
        raise ValueError("Old film duplicated")
    for h in VIEWS:
        name = f"{h}.mp4"
        prior = root.parent / "Junction"
        earlier = inspect(prior / "review" / name, ff, audio(prior / f"{h}.wav"))
        pixels = inspect(dest / name, ff, audio(root / f"{h}.wav"))
        if len(pixels) != COUNT:
            raise ValueError("Length")
        verify_timing(pixels, earlier, h)
        verify_fire(dest / name, ff, h)
        stills = verify_sky(dest, h, pixels)
        if h == 40 and np.mean(abs(luma(dest / "cover.webp") - stills["sun", 232])) > 2:
            raise ValueError("Cover out of date")
    if pins != read_media(dest, FILES) or old != controls(root):
        raise ValueError("Media changed during decode")
    return pins, old


def page(pins, earlier):
    if set(pins) != FILES or set(earlier) != MOVIES:
        raise ValueError("Incomplete page")
    template = (HERE / "vale_take.html").read_text(encoding="utf8")
    for tag, data in (("__MEDIA__", pins), ("__EARLIER__", earlier)):
        if template.count(tag) != 1 or any(
            not re.fullmatch("[0-9a-f]{64}", v) for v in data.values()
        ):
            raise ValueError("Invalid manifest")
        template = template.replace(
            tag, json.dumps(data, sort_keys=True, separators=(",", ":"))
        )
    return template.encode()


def site(root, study="ValeTake"):
    repo = HERE.resolve(strict=True).parents[2]
    saved = (
        repo.parent.parent
        if repo.parent.name == "Court" and repo.parent.parent.name == "Saved"
        else repo / "Saved"
    )
    folder = saved / "Art"
    if (
        root.resolve(strict=True) != saved / "Court/Organic" / study
        or folder.resolve() != folder
        or not all((folder / name).is_file() for name in ("index.html", "latest.js"))
    ):
        raise ValueError("Use the private gallery")
    return folder


def release(root, ff, publish):
    from deck_review import snapshot

    folder = site(root) if publish else None
    pins, old = evidence(root, ff)
    content = page(pins, old)
    record = {"html": sha256(content).hexdigest(), "media": pins, "earlier": old}
    if not publish:
        (root / "candidate.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        return
    if record != json.loads((HERE / "vale_take.json").read_bytes()):
        raise ValueError("Unselected player or film")
    snapshot(root, pins, FILES)
    temp = None
    try:
        with NamedTemporaryFile(dir=folder, suffix=".new", delete=False) as output:
            temp = Path(output.name)
            output.write(content)
        check = subprocess.check_output(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(HERE / "vale_take_read.py"),
                str(root),
            ],
            timeout=45,
        )
        if json.loads(check) != [pins, old]:
            raise ValueError("Media readback")
        temp.replace(folder / "vale.html")
    finally:
        if temp:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    mode, path, scripts, ff = sys.argv[1:]
    root = Path(path).resolve(strict=True)
    # As with the Blender jobs, use the trusted support source checkout
    # documented in VALE_TAKE.md. Isolated readback has no support path.
    stage = Path(scripts).resolve(strict=True)
    sys.path.append(str(stage))
    if mode not in ("verify", "publish"):
        raise ValueError(mode)
    release(root, Path(ff).resolve(strict=True), mode == "publish")
