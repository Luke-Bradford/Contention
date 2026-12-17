"""Directional light and filtering for upper smoke. Both sheets are linear."""

import json
from pathlib import Path
import sys
from operator import index
from math import cos, sin
import numpy as np
from deck_draw import weights, mip
from deck_check import sheet
from deck_fire import digest, HERE
from smoke_cells import NAMES, TILE, STEPS, TRACKS
from smoke_bounds import outline, MIPS, area

PIN = "smoke_light.json"


def validate(a, b):
    for data in (a, b):
        if data.shape != (64, TILE, TILE, 4) or data.dtype != np.uint8:
            raise ValueError("Smoke layout")
        if np.any(data[..., :3] > data[..., 3:]):
            raise ValueError("Unassociated light")
    alpha = a[..., 3]
    if not np.array_equal(alpha, b[..., 3]):
        raise ValueError("Light registration")
    if min(a[..., :3].max(axis=(1, 2)).min(), b[..., :3].max(axis=(1, 2)).min()) == 0:
        raise ValueError("Empty light channel")
    loss = alpha.astype("f").reshape(len(TRACKS), STEPS, TILE, TILE) / 255
    motion = np.abs(np.diff(loss, axis=1)).mean(axis=(2, 3))
    if (
        motion.min() < 0.005
        or motion.max() > 0.085
        or loss.mean(axis=(2, 3)).min() < 0.025
    ):
        raise ValueError("Discontinuous or static smoke")
    polygon, triangles = outline(alpha)
    return dict(
        uv=polygon.tolist(),
        triangles=triangles,
        area_fraction=round(area(polygon), 6),
        box_steps=list(MIPS),
        min_delta=round(float(motion.min()), 6),
        max_delta=round(float(motion.max()), 6),
    )


def inspect(root):
    kit = root / "Kit"
    paths = [kit / name for name in NAMES]
    a, b = [sheet(p, 8, TILE) for p in paths]
    rec = dict(
        sha256={p.name: digest(p) for p in paths},
        grid=[8, 8],
        tile_px=TILE,
        frames_per_sequence=STEPS,
        channels=[
            ["right", "left", "top", "alpha"],
            ["bottom", "back", "front", "alpha"],
        ],
        linear_premultiplied=True,
        presentation_only=True,
        **validate(a, b),
    )
    return a, b, rec


def load(root, height):
    if height not in (40, 150):
        raise ValueError("Camera height")
    a, b, record = inspect(root)
    if record != json.loads((HERE / PIN).read_bytes()) or record != json.loads(
        (root / "Kit" / PIN).read_bytes()
    ):
        raise ValueError("Unselected plume")
    v = np.concatenate([a[..., :3], b], axis=-1).astype("f") / 255
    if height == 150:
        v = v.reshape(64, 64, 2, 64, 2, 7).mean(axis=(2, 4))
    return v


def motion(k, progress):
    try:
        k = index(k)
    except TypeError as error:
        raise ValueError("Invalid smoke sequence") from error
    if k not in range(len(TRACKS)) or not 0 <= progress <= 1:
        raise ValueError("Smoke age or sequence")
    phase = (STEPS - 1) * progress
    lo = min(int(phase), STEPS - 2)
    return k * STEPS + lo, phase - lo


def sunlight(cam, turn):
    # Image rows run downward. Turn the lighting axes along with the particle.
    x = cos(turn) * cam.right - sin(turn) * cam.up
    y = sin(turn) * cam.right + cos(turn) * cam.up
    return weights(cam.sun, x, y, cam.back)


def scatter(incoming):
    high = np.clip(incoming, 0, 1) ** 3.45
    return 0.0019 + high * np.array([0.113, 0.088, 0.068], dtype="f")


def lower(folder, cam):
    # The existing lower sheet stores straight six-way data. Shade in the
    # same frame as the upper curls and preserve heat near the opening.
    axes = sunlight(cam, cam.angle)
    a = sheet(folder / "wreck_plume.png")[..., 3].astype("f") / 255
    intensity = np.zeros_like(a)
    for side, w in (("rlt", axes[:3]), ("bbf", axes[3:])):
        tex = sheet(folder / f"wreck_plume_{side}.png")
        intensity += (tex[..., :3].astype("f") @ w) / 255
    colour = scatter(intensity[..., None])
    heat = np.exp(-(((np.arange(256, dtype="f") - 217) / 27) ** 2))
    colour += heat[None, :, None, None] * np.array([0.066, 0.016, 0.003])
    return mip(
        np.concatenate([colour, (a * 0.95)[..., None]], axis=-1),
        256 if cam.h == 40 else 128,
    )


def light(field, k, progress, cam, turn):
    i, f = motion(k, progress)
    cell = field[i] * (1 - f) + field[i + 1] * f
    alpha = cell[..., 6:]
    w = sunlight(cam, turn)
    incoming = (cell[..., :6] @ w)[..., None] / np.maximum(1e-5, alpha)
    return np.concatenate([scatter(incoming) * alpha, alpha], axis=-1)


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    if mode == "candidate":
        _, _, record = inspect(root)
        with (root / "Kit" / PIN).open("x", encoding="utf8", newline="\n") as dest:
            json.dump(record, dest, indent=2)
            dest.write("\n")
    elif mode == "verify":
        for h in (40, 150):
            print(h, load(root, h).shape)
    else:
        raise ValueError(mode)
