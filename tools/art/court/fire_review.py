"""Publish the new and previous fire in one player, with separate media pins."""

import json
from pathlib import Path
import sys
import subprocess

import numpy as np

from deck_fire import HERE, HEIGHTS
import deck_review as review
from fire_volume import load
from fire_ranges import limits
from runoff_stage import VARIANTS, COUNT, SECONDS
from runoff_review import FILES, compare
from runoff import verify


def previous():
    rec = json.loads((HERE / "runoff_review.json").read_bytes())
    # Validate the earlier filename set and digest syntax before embedding.
    review.page(rec["media"], FILES, "runoff_review.html")
    return rec["media"]


def player(pins, files=FILES, template="fire_review.html"):
    html = review.page(pins, files, template)
    for slot, name in (
        (b"__STYLE__", "burnout.css"),
        (b"__CONTROLS__", "burnout_controls.js"),
        (b"__BIND__", "burnout_bind.js"),
    ):
        if html.count(slot) != 1:
            raise ValueError("Missing player part")
        html = html.replace(
            slot, (HERE / name).read_text(encoding="utf8").rstrip("\n").encode()
        )
    if html.count(b"__PREVIOUS__") != 1:
        raise ValueError("Missing comparison")
    return html.replace(
        b"__PREVIOUS__",
        json.dumps(previous(), sort_keys=True, separators=(",", ":")).encode(),
    )


def motion(rgb):
    """How much of the bright silhouette stays fixed after eight frames?"""
    if rgb.shape[0] != 72 or rgb.shape[-1] != 3:
        raise ValueError("Expected 72 RGB frames")
    red, green, blue = np.moveaxis(rgb.astype(np.int16), -1, 0)
    warm = (red > 207) & (green > 87) & (green - blue > 22) & (red - blue > 68)
    a, b = warm[:64], warm[8:]
    area = warm.sum(axis=(1, 2))
    if area.min() == 0:
        raise ValueError("Fire vanished")
    score = (a & b).sum(axis=(1, 2)) / (a | b).sum(axis=(1, 2))
    return float(np.median(area[:64])), float(np.median(score))


def footprint(path, h, ff):
    # Preserve original pixels and both fixed views. The crops exclude
    # the changing reflection and the secondary fire.
    x, y, w, height = {40: (966, 402, 90, 106), 150: (961, 496, 32, 34)}[h]
    raw = subprocess.check_output(
        [
            ff,
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            path,
            "-frames:v",
            "72",
            "-vf",
            f"crop={w}:{height}:{x}:{y}",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    return motion(np.frombuffer(raw, np.uint8).reshape(72, height, w, 3))


def compare_motion(before, after):
    # A smaller or disappearing flame alone cannot pass this motion check.
    previous_area, previous_score = before
    area, score = after
    if not (area >= 0.5 * previous_area and 0.2 < score < previous_score - 0.08):
        raise ValueError(f"Inspect the fire at speed {before} -> {after}")


def evidence(root, ff):
    limits(root, load(root))
    verify(root.parent / "Runoff")
    review.check_snapshot(root.parent / "Runoff/review", previous(), FILES)
    pins = review.read_media(root / "light", FILES)
    if set(pins.values()) & set(previous().values()):
        raise ValueError("Expected new media")
    for h in HEIGHTS:
        compare(
            h, *(review.inspect(root, t + str(h), ff, COUNT, SECONDS) for t in VARIANTS)
        )
        movie = f"spill{h}.mp4"
        before = footprint(root.parent / "Runoff/review" / movie, h, ff)
        after = footprint(root / "light" / movie, h, ff)
        compare_motion(before, after)
        print(h, "median pixels, overlap", before, after)
    review.check_cover(root)
    return pins


if __name__ == "__main__":
    if sys.argv[1:2] == ["read-media"]:
        (arg,) = sys.argv[2:]
        folder = Path(arg)
        review.check_snapshot(folder.parent.parent / "Runoff/review", previous(), FILES)
        print(json.dumps(review.read_media(folder, FILES)))
        sys.exit(0)
    command, arg, ff = sys.argv[1:]
    root = Path(arg).resolve(strict=True)
    if command == "cover":
        review.cover(root, ff, "spill40.mp4", "3.03")
    elif command in ("verify", "publish"):
        review.release(
            root,
            ff,
            command == "publish",
            evidence_fn=evidence,
            render=player,
            files=FILES,
            collection="Volume",
            module="fire_review",
            link="volume.html",
        )
    else:
        raise ValueError(command)
