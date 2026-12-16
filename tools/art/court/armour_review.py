"""Install seven films after verifying the truck, HOT cab and COLD bodywork pins."""

from contextlib import ExitStack, suppress
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np

import armour_audio as audio
from armour_motion import COUNT, FPS, REGION, HERE, HITS, LEAD, digest, verify
from armour_sheets import verify as sheets
from cab_review import COLD, HOT, hashes
from exchange_proof import decode
from exchange_review import (
    COUNT as TRUCK_COUNT,
    FILMS as TRUCKS,
    CLOSE,
    check_image,
    encode_frames,
)

FOLDERS = {"40": "near", "150": "wide", "detail": "orbit"}
FILMS = {"armour" + view + ".mp4" for view in FOLDERS}


def source_frames(root, view):
    source = root / FOLDERS[view]
    background = None
    if view == "150":
        check_image(source / "wide.png", (1280, 720))
        background = (source / "wide.png", *REGION[:2])
    files = [source / f"{i:04}.png" for i in range(COUNT)]
    for path in files:
        check_image(path, REGION[2:] if background else (1280, 720))
    return files, background


# Pixel windows in the two locked 1280 x 720 cameras, before viewer scaling.
# The close camera travels with the subject and loses sight of the other vehicle.
WINDOWS = {
    "40": ((963, 342, 1060, 426), (581, 301, 871, 393), (249, 282, 511, 374)),
    "150": ((737, 350, 776, 399), (621, 340, 719, 387), (505, 318, 606, 381)),
}


def picture_check(ffmpeg, movie, view):
    if view == "detail":
        return
    origin, transit, arrival = WINDOWS[view]
    x, y = arrival[0] // 2 * 2, arrival[1] // 2 * 2
    width, height = origin[2] - x, origin[3] - y
    width += width % 2
    height += height % 2
    filt = f"crop={width}:{height}:{x}:{y},extractplanes=y"
    raw = decode(
        ffmpeg, movie, ["-an", "-vf", filt, "-pix_fmt", "gray", "-f", "rawvideo"]
    )
    frames = np.frombuffer(raw, np.uint8).reshape(COUNT, height, width)

    def flash(frame, box):
        left, top, right, bottom = box
        prev, now = frames[
            frame - 1 : frame + 1, top - y : bottom - y, left - x : right - x
        ].astype(np.int16)
        # Require a bright new pixel in this window, not a static white detail.
        delta = (now - prev)[now >= 150]
        return int(delta.max(initial=0))

    results = []
    for hit, lead in zip(HITS, LEAD, strict=True):
        start = hit - lead
        levels = [
            flash(start, origin),
            *(flash(i, transit) for i in range(start + 1, hit)),
            flash(hit, arrival),
        ]
        if min(levels) < 70:
            raise ValueError(f"Check {movie} at frames {start} to {hit}: {levels}")
        results.append(levels)
    print(view, "luma changes", results)


def sound_check(ffmpeg, movie, ref):
    raw = decode(
        ffmpeg, movie, ["-vn", "-ac", "2", "-ar", str(audio.RATE), "-f", "f32le"]
    )
    pcm = np.frombuffer(raw, "<f4").reshape(-1, 2)[: audio.FRAMES]
    if pcm.shape != ref.shape or not np.max(abs(pcm)) < 1.0:
        raise ValueError("Short or clipped mix")
    correlation = [
        np.corrcoef(channel, original)[0, 1]
        for channel, original in zip(pcm.T, ref.T, strict=True)
    ]
    if not np.min(correlation) > 0.96:
        raise ValueError("Different soundtrack")
    print(
        movie.name,
        movie.stat().st_size,
        "bytes, peak",
        round(float(abs(pcm).max()), 4),
        "correlation",
        np.round(correlation, 4).tolist(),
    )


def movie(root, dest, view, ffmpeg, cues, bank):
    files, background = source_frames(root, view)
    pcm = audio.mix(cues, bank, view)
    track = dest / ("armour" + view + ".wav")
    target = track.with_suffix(".mp4")
    if target.exists() or track.exists():
        raise FileExistsError(target)
    audio.write(track, pcm)
    try:
        encode_frames(files, ffmpeg, track, target, background)
        picture_check(ffmpeg, target, view)
        sound_check(ffmpeg, target, pcm)
    finally:
        track.unlink(missing_ok=True)


def encode(root, work, ffmpeg):
    dest = root / "review"
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    records = verify(root / "Bodywork")
    sheets(root / "AirCards")
    cuts = audio.bank(work)
    stage = root / ("encode-" + uuid4().hex)
    stage.mkdir()

    def drop_empty(folder):
        with suppress(OSError):
            folder.rmdir()

    with ExitStack() as rollback:
        rollback.callback(drop_empty, stage)
        for view in FOLDERS:
            rollback.callback(
                (stage / ("armour" + view + ".mp4")).unlink, missing_ok=True
            )
            rollback.callback(
                (stage / ("armour" + view + ".wav")).unlink, missing_ok=True
            )
            movie(root, stage, view, ffmpeg, records, cuts)
        hashes(stage, FILMS)
        dest.mkdir()
        rollback.callback(drop_empty, dest)
        for name in sorted(FILMS):
            output = dest / name
            with output.open("xb") as stream:
                rollback.callback(output.unlink, missing_ok=True)
                stream.write((stage / name).read_bytes())
            (stage / name).unlink()
        stage.rmdir()
        rollback.pop_all()


def page(armour, trucks):
    template = (HERE / "armour_review.html").read_text(encoding="utf8")
    for mark, value in [
        ("__MEDIA__", trucks),
        ("__ARMOUR__", armour),
        ("__FPS__", FPS),
        ("__COUNT__", COUNT),
        ("__TRUCK__", TRUCK_COUNT),
    ]:
        if template.count(mark) != 1:
            raise ValueError("Check " + mark)
        template = template.replace(mark, json.dumps(value, sort_keys=True))
    return template.encode("utf8")


def checked(folder, filenames, pins):
    meta = hashes(folder / "review", filenames)
    if meta != json.loads((HERE / (pins + ".json")).read_bytes()):
        raise ValueError("Different film release " + pins)
    return meta


def publish(root):
    if root.parts[-3:] != ("Court", "Organic", "Armour"):
        raise ValueError("Wrong private folder")
    site = root.parents[2] / "Art"
    if site.resolve() != site or not (site / "index.html").is_file():
        raise ValueError("Gallery is missing")
    verify(root / "Bodywork")
    sheets(root / "AirCards")
    if digest(site / "cab-fire.html") != CLOSE:
        raise ValueError("Missing cab detail")
    checked(root.parent / "CabFire", HOT, "cab_review")
    checked(root.parent / "Bodywork", COLD, "bodywork_review")
    trucks = checked(root.parent / "Exchange", TRUCKS, "exchange_review")
    armour = checked(root, FILMS, "armour_review")
    content = page(armour, trucks)
    dest = site / "vehicles.html"
    temporary = None
    try:
        with NamedTemporaryFile(
            dir=site, prefix="vehicles-", suffix=".new", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(dest)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(dest, digest(dest))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        encode(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 2:
        publish(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("armour_review.py ARMOUR [WORK FFMPEG]")
