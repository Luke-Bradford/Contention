"""Publish one smoke comparison, retaining the exact two earlier releases."""

from pathlib import Path
import sys
import json
import subprocess
import numpy as np
import deck_review as review
import fire_review as control
from deck_fire import HERE, HEIGHTS, digest
from runoff_review import FILES, compare
from runoff_stage import VARIANTS, COUNT, SECONDS
from smoke_light import load
from smoke_stage import check_plate


def earlier():
    pins = json.loads((HERE / "fire_review.json").read_bytes())["media"]
    control.player(pins)
    return pins


def controls(root):
    # Verification also supports a separate rebuild tree. Only release()
    # can publish and checks the canonical gallery location before evidence().
    root = root.resolve(strict=True)
    if root.name != "Drift":
        raise ValueError("Expected a Drift directory")
    for name, pins in (("Volume", earlier()), ("Runoff", control.previous())):
        sibling = root.parent / name
        if sibling.resolve(strict=True) != sibling:
            raise ValueError("Linked control directory")
        review.check_snapshot(sibling / "review", pins, FILES)


def player(pins, files=FILES, template="smoke_review.html"):
    html = control.player(pins, files, template)
    if html.count(b"__VOLUME__") != 1:
        raise ValueError("Missing fire control")
    return html.replace(
        b"__VOLUME__",
        json.dumps(earlier(), sort_keys=True, separators=(",", ":")).encode(),
    )


def difference(h, new, old):
    # Crops at 640 by 360 avoid the flame, surface reflection and spill.
    roi = {40: np.s_[:, 0:107, 284:441], 150: np.s_[:, 78:150, 303:363]}[h]
    x, y = new[roi], old[roi]
    background = y[-8:].mean(axis=0)
    delta = abs(x - y)
    active = float(delta[:96].mean())
    drift = float(delta[172:184].mean())
    cold = float(delta[-8:].mean())
    still = float(abs(new[:, :, :110] - old[:, :, :110]).mean())
    motion = float(abs(np.diff(x[:96], axis=0)).mean())
    if active <= 3 or drift <= 0.5 or cold > 1.6 or still > 1.1 or motion < 0.4:
        raise ValueError(f"Check smoke and camera {active, drift, cold, still, motion}")
    # Report low-light contrast separately. A brighter image or a darker
    # plume alone cannot establish whether it reads better.
    shade = background < 50
    if not shade.any():
        raise ValueError("No dark reference")
    dark = [float(abs(v[:96, shade] - background[shade]).mean()) for v in (y, x)]
    return np.round([active, drift, cold, still, motion, *dark], 3).tolist()


def reference(folder, label, ff):
    raw = subprocess.check_output(
        [
            ff,
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            folder / (label + ".mp4"),
            "-map",
            "0:v",
            "-vf",
            "scale=640:360",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    return np.frombuffer(raw, np.uint8).reshape(COUNT, 360, 640).astype("f")


def evidence(root, ff):
    controls(root)
    pins = review.read_media(root / "light", FILES)
    if set(pins.values()) & (
        set(earlier().values()) | set(control.previous().values())
    ):
        raise ValueError("Reused movie or cover")
    old = root.parent / "Volume"
    for h in HEIGHTS:
        check_plate(root, h)
        load(root, h)
        variants = []
        for take in VARIANTS:
            label = take + str(h)
            if digest(root / (label + ".wav")) != digest(old / (label + ".wav")):
                raise ValueError("Sound guide changed")
            frames = review.inspect(root, label, ff, COUNT, SECONDS)
            report = difference(h, frames, reference(old / "review", label, ff))
            print(
                label,
                "active, drift, cold, still, motion, shade before and after",
                report,
            )
            variants.append(frames)
        compare(h, *variants)
    review.check_cover(root)
    return pins


if __name__ == "__main__":
    if sys.argv[1:2] == ["read-media"]:
        (arg,) = sys.argv[2:]
        folder = Path(arg)
        controls(folder.parent)
        print(json.dumps(review.read_media(folder, FILES)))
        sys.exit(0)
    mode, arg, ff = sys.argv[1:]
    root = Path(arg).resolve(strict=True)
    if mode == "cover":
        review.cover(root, ff, "spill40.mp4", "3.03")
    elif mode in ("verify", "publish"):
        review.release(
            root,
            ff,
            mode == "publish",
            evidence_fn=evidence,
            render=player,
            files=FILES,
            collection="Drift",
            module="smoke_review",
            link="drift.html",
        )
    else:
        raise ValueError(mode)
