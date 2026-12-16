"""Gate the two cuts at the same height, angle, light and time."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
import sys

import numpy as np

from junction_clock import HERE, SKIES, VIEWS
from junction_review import decode_movie, screen
from aftermath_clock import START, END, LANDINGS, ANGLES, FILES, LEAD_XYZ
from aftermath_review import guide, compare, luma, check_movie, deliver
from shear_kit import check
from shear_movie import measures

STILLS = {
    f"{h}_{sky}_{angle}_aftermath.webp"
    for h in VIEWS
    for sky in SKIES
    for angle in ANGLES
}
COVERS = {f"{h}_{cut}.webp" for h in VIEWS for cut in ("earlier", "revised")}
MEDIA = STILLS | COVERS | {"40.mp4", "150.mp4"}
CONTROLS = {name for name in FILES if not name.endswith("_mobility.webp")}


def survey(root, verbose=False):
    old = root.parent / "Aftermath/review"
    for h in VIEWS:
        for angle in ANGLES:
            day = None
            for sky in SKIES:
                stem = f"{h}_{sky}_{angle}_"
                name = stem + "aftermath.webp"
                new = luma(root / "light" / name)
                prev = luma(old / name)
                parked = luma(old / (stem + "parked.webp"))
                burnt = luma(old / (stem + "burnt.webp"))
                prior = compare(
                    (prev, parked, burnt, luma(old / (stem + "mobility.webp"))),
                    h,
                    angle,
                )
                current = compare((new, parked, burnt, prev), h, angle)
                if day is not None and float(abs(new - day).mean()) < 2:
                    raise ValueError("Duplicate skies")
                day = new
                if verbose:
                    print(h, sky, angle, np.round([prior[0], *current], 3), flush=True)


def landing(before, after, h):
    x, y = screen(LEAD_XYZ, h)
    r = 27 if h == 40 else 9
    frames = [t - START for t in LANDINGS]
    box = np.s_[frames, y - r : y + r, x - r : x + r]
    delta = abs(before[box].astype("f") - after[box]).mean(axis=(1, 2))
    if delta.min() < 1:
        raise ValueError("No visible change near the landing")
    print(h, "matched frame differences", np.round(delta, 3))


def references():
    data = json.loads((HERE / "aftermath_review.json").read_bytes())
    return {name: data["media"][name] for name in sorted(CONTROLS)}


def page(pins):
    source = (HERE / "shear.html").read_text(encoding="utf8")
    controls = references()
    if set(pins) != MEDIA or any(
        not re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()
    ):
        raise ValueError("Missing or invalid media")
    style = (
        (HERE / "aftermath.html")
        .read_text(encoding="utf8")
        .split("<style>")[1]
        .split("</style>")[0]
    )
    for token, value in (
        ("__STYLE__", style.strip()),
        ("__SHEAR__", json.dumps(pins, sort_keys=True, separators=(",", ":"))),
        ("__MEDIA__", json.dumps(controls, sort_keys=True, separators=(",", ":"))),
    ):
        if source.count(token) != 1:
            raise ValueError(token)
        source = source.replace(token, value)
    return source.encode("utf8")


def stage_still(path, data):
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent, suffix=".webp", delete=False) as f:
            temp = Path(f.name)
            f.write(data)
        luma(temp)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def cover(root, ff, h, write=False):
    if h not in VIEWS:
        raise ValueError("Camera height")
    # Pick the same 24 fps frame as At landing in the player. Extract from
    # the two final decodes so the site never presents a cleaner render.
    for cut, folder in (
        ("earlier", root.parent / "Aftermath/review"),
        ("revised", root / "light"),
    ):
        path = root / "light" / f"{h}_{cut}.webp"
        cmd = [
            ff,
            "-v",
            "error",
            "-nostdin",
            "-threads",
            "2",
            "-i",
            folder / f"{h}.mp4",
            "-vf",
            f"select=eq(n\\,{min(LANDINGS) - START})",
            "-frames:v",
            "1",
            "-threads",
            "1",
            "-c:v",
            "libwebp",
            "-quality",
            "94",
            "-f",
            "webp",
            "pipe:1",
        ]
        data = subprocess.check_output(cmd, timeout=45)
        if not data.startswith(b"RIFF") or len(data) < 5000:
            raise ValueError("Missing landing frame")
        if write:
            stage_still(path, data)
        if path.read_bytes() != data:
            raise ValueError("Landing preview differs from the film")
        luma(path)


def check_distinct(pins, previous):
    # A preview can legitimately match a still. Reject duplicate choices
    # within each comparison, with the two names needed to diagnose it.
    seen = {}
    for study, items in (("Aftermath", previous), ("Shear", pins)):
        for name, digest in sorted(items.items()):
            group = "preview" if name in COVERS else Path(name).suffix
            key = (group, digest)
            path = study + "/" + name
            if key in seen:
                raise ValueError(f"Duplicate {group} in {seen[key]} and {path}")
            seen[key] = path


def release(root, ff, publish):
    from deck_review import read_media
    from aftermath_mask import verify

    prior = root.parent / "Aftermath"
    previous = json.loads((HERE / "aftermath_review.json").read_bytes())["media"]
    folder = root / "light"
    verify(prior / "Contact")
    check(root, True)
    if read_media(prior / "review", FILES) != previous:
        raise ValueError("Previous study changed")
    names = {p.name for p in folder.iterdir()}
    if names - COVERS != MEDIA - COVERS:
        raise ValueError("Unexpected or incomplete working set")
    before = read_media(folder, names)
    for h in VIEWS:
        cover(root, ff, h, write=not publish)
    pins = read_media(folder, MEDIA)
    if any(pins[n] != before[n] for n in MEDIA - COVERS):
        raise ValueError("Source changed during preview extraction")
    check_distinct(pins, previous)
    survey(root, True)
    for h in VIEWS:
        rows = json.loads((root / f"coverage{h}.json").read_bytes())
        print(h, measures(rows))
        pcm = guide(prior, h)
        clips = []
        for path in (prior / "review", folder):
            pixels, corr = decode_movie(path / f"{h}.mp4", ff, pcm, END - START)
            check_movie(pixels, h)
            clips.append(pixels)
            print(h, "guide correlation", np.round(corr, 5))
        landing(*clips, h)
    if (
        pins != read_media(folder, MEDIA)
        or read_media(prior / "review", FILES) != previous
    ):
        raise ValueError("Files changed during decode")
    content = page(pins)
    print(sha256(content).hexdigest())
    deliver(root, publish, pins, content, "Shear", MEDIA, references())


if __name__ == "__main__":
    action, path, street, smoke, ff = sys.argv[1:]
    if action not in ("verify", "publish"):
        raise ValueError(action)
    sys.path.extend(str(Path(s).resolve(strict=True)) for s in (street, smoke))
    release(
        Path(path).resolve(strict=True),
        Path(ff).resolve(strict=True),
        action == "publish",
    )
