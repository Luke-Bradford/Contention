"""Verify both 3 s clips and all 48 stills before exposing the local comparison."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image

from aftermath_clock import START, END, CASES, ANGLES, FILES, LEAD_XYZ
from aftermath_compose import guide
from junction_clock import HERE, SKIES, VIEWS, trace
from junction_review import decode_movie, SIZE, local_change, screen
from mobility import CONTACT
from vale_take_review import site


def luma(path):
    with Image.open(path) as im:
        if im.size != SIZE or im.format != "WEBP" or getattr(im, "n_frames", 1) != 1:
            raise ValueError("Wrong still")
        return np.array(im.convert("L"), dtype="f")


def compare(images, h, angle):
    b, a, c, earlier = images
    x, y = (4 * v for v in screen(LEAD_XYZ, h)) if angle == "street" else (640, 360)
    radius = 117 if h == 40 else 39
    y -= radius // 7
    box = np.s_[y - radius : y + radius, x - radius : x + radius]
    # Catch stale files, mismatched skies or missing local differences.
    # Pixel differences do not establish whether people recognise the states.
    delta = [float(abs(b[box] - control[box]).mean()) for control in (a, c, earlier)]
    if min(delta) < 1.4 or delta[0] < 3.6 or (a[box] - c[box]).mean() < 12:
        raise ValueError("Missing one of the stopped outcomes")
    if (
        max(float(abs(b[:108] - control[:108]).mean()) for control in (a, c, earlier))
        > 2
    ):
        raise ValueError("Different background")
    return delta


def check_stills(folder, h):
    for angle in ANGLES:
        day = None
        for sky in SKIES:
            images = [luma(folder / f"{h}_{sky}_{angle}_{key}.webp") for key in CASES]
            delta = compare(images, h, angle)
            if (
                day is not None
                and min(
                    float(abs(u - v).mean()) for u, v in zip(day, images, strict=True)
                )
                < 2
            ):
                raise ValueError("Lighting unchanged")
            day = images
            print(h, sky, angle, "differences", np.round(delta, 2))


def check_movie(pixels, h):
    if pixels.shape != (END - START, 180, 320):
        raise ValueError("Wrong clip")
    (event,) = [e for e in trace() if e["contact"] == CONTACT]
    flash = local_change(pixels, event["departure"] - START, event["from_m"], h)
    hit = local_change(pixels, CONTACT - START, event["to_m"], h)
    x, y = screen(LEAD_XYZ, h)
    r = 27 if h == 40 else 9
    lead = pixels[:, y - r : y + r, x - r : x + r]
    change = float(abs(lead[-1] - lead[0]).mean())
    if min(hit, flash) < 42 or change < 3:
        raise ValueError("Missing departure, contact or aftermath")
    print(h, "departure, contact, change", flash, hit, round(change, 2))


def evidence(root, ff):
    from deck_review import read_media
    from aftermath_mask import verify

    verify(root / "Contact")
    dest = root / "light"
    pins = read_media(dest, FILES)
    if len(set(pins.values())) != len(FILES):
        raise ValueError("Duplicated media")
    for h in VIEWS:
        check_stills(dest, h)
        pixels, corr = decode_movie(dest / f"{h}.mp4", ff, guide(root, h), END - START)
        check_movie(pixels, h)
        print(h, "stereo", np.round(corr, 5))
    if pins != read_media(dest, FILES):
        raise ValueError("Files changed during decode")
    return pins


def page(pins):
    html = (HERE / "aftermath.html").read_text(encoding="utf8")
    if (
        set(pins) != FILES
        or html.count("__MEDIA__") != 1
        or any(not re.fullmatch("[0-9a-f]{64}", v) for v in pins.values())
    ):
        raise ValueError("Unverified media")
    return html.replace(
        "__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":"))
    ).encode("utf8")


def release(root, ff, publish):
    pins = evidence(root, ff)
    deliver(root, publish, pins, page(pins), "Aftermath", FILES)


def deliver(root, publish, pins, content, study, files, controls=None):
    from deck_review import snapshot

    if study not in ("Aftermath", "Shear", "Cooling", "Volley", "Cinders"):
        raise ValueError("Unknown vehicle review")
    key = study.lower()
    folder = site(root, study) if publish else None
    record = {"html": sha256(content).hexdigest(), "media": pins}
    if controls is not None:
        record["controls"] = controls
    if not publish:
        (root / "candidate.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        return
    if record != json.loads((HERE / (key + "_review.json")).read_bytes()):
        raise ValueError("Player or media changed")
    snapshot(root, pins, files)
    temp = None
    try:
        with NamedTemporaryFile(dir=folder, suffix=".new", delete=False) as file:
            temp = Path(file.name)
            file.write(content)
        check = subprocess.check_output(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(HERE / "vale_take_read.py"),
                str(root),
                key,
            ],
            timeout=45,
        )
        if json.loads(check) != [pins, controls or {}] or temp.read_bytes() != content:
            raise ValueError("Review readback failed")
        temp.replace(folder / (key + ".html"))
    finally:
        if temp:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    mode, path, scripts, ff = sys.argv[1:]
    if mode not in ("verify", "publish"):
        raise ValueError("Review action")
    sys.path.append(str(Path(scripts).resolve(strict=True)))
    release(
        Path(path).resolve(strict=True),
        Path(ff).resolve(strict=True),
        mode == "publish",
    )
