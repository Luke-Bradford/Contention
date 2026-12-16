"""Check colour space, six-way registration, flame shape and loop continuity."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

from deck_fire import CONTROL, HERE, OXIDE, checked

OLD_TRAIL = "e6bcf11ff1d6067d2279483990c1321b2cccba98d8ba29e376a69313dfce4c63"
LAYOUT = {
    "wreck_flame.png",
    "wreck_plume.png",
    "wreck_plume_rlt.png",
    "wreck_plume_bbf.png",
    "wreck_curls.png",
    "oxide.png",
}


def sheet(path, n=8, size=256):
    with Image.open(path) as src:
        if (
            src.mode != "RGBA"
            or src.size != (n * size, n * size)
            or src.format != "PNG"
        ):
            raise ValueError(f"Wrong atlas format: {path}")
        data = np.array(src)
    return (
        data.reshape(n, size, n, size, 4)
        .transpose(0, 2, 1, 3, 4)
        .reshape(n * n, size, size, 4)
    )


def srgb(x):
    return np.where(x < 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def alpha_stats(tiles):
    a = tiles[..., 3].astype("f") / 255
    delta = np.mean(abs(a - np.roll(a, 1, axis=0)), axis=(1, 2))
    # Long runs of columns ending at exactly one height indicate a flat foot.
    feet = []
    for frame in a:
        solid = frame > 0.31
        active = solid.any(axis=0)
        if not active.any():
            raise ValueError("Empty tile")
        last = solid[::-1, active].argmax(axis=0)
        feet.append(np.bincount(last).max() / len(last))
    mass = a.sum(axis=(1, 2))
    return dict(
        min_coverage=round(float(mass.min()), 2),
        max_coverage=round(float(mass.max()), 2),
        flat_median=round(float(np.median(feet)), 4),
        flat_peak=round(float(max(feet)), 4),
        change_median=round(float(np.median(delta)), 6),
        wrap=round(float(delta[0]), 6),
        change_peak=round(float(delta.max()), 6),
    )


def validate(tiles, loop=True):
    alpha = tiles[..., 3]
    if any(
        x.any()
        for x in (alpha[:, :6], alpha[:, -6:], alpha[:, :, :6], alpha[:, :, -6:])
    ):
        raise ValueError("Insufficient gutter")
    stats = alpha_stats(tiles)
    if stats["min_coverage"] < 900:
        raise ValueError("Sparse tile")
    if loop:
        if stats["flat_peak"] > 0.34:
            raise ValueError("Straight lower edge")
        delta = abs(alpha.astype("f") - np.roll(alpha, 1, axis=0)).mean(axis=(1, 2))
        if np.min(delta) < 0.02 or delta.max() > 3.25 * np.median(delta):
            raise ValueError("Frozen or jumping animation")
    return stats


def control(root):
    source = root.parent.parent / "Combat/Followup/Textures"
    for file, pin in CONTROL.items():
        checked(source / file, pin)
    checked(root / "control.png", OLD_TRAIL)
    return source


def verify(dest, approved=True):
    rec = json.loads((dest / "wreck_fire.json").read_bytes())
    if approved and rec != json.loads((HERE / "wreck_fire.json").read_bytes()):
        raise ValueError("Unreviewed art package")
    if set(rec["sha256"]) != LAYOUT or rec["sha256"]["oxide.png"] != OXIDE:
        raise ValueError("Wrong files")
    path = dest / "Textures"
    for file, pin in rec["sha256"].items():
        checked(path / file, pin)
    components = []
    for name, duration, colour, extra in [
        ("wreck_flame", 2.5, "linear emissive", []),
        ("wreck_plume", 5.0, "sRGB", ["wreck_plume_rlt.png", "wreck_plume_bbf.png"]),
    ]:
        components.append(
            dict(
                name=name,
                duration_s=duration,
                loop=True,
                frames=64,
                grid=[8, 8],
                tile_px=256,
                pivot_uv=[0.5, 246 / 256],
                alpha="straight",
                order="row-major top left",
                colour=colour,
                data_linear=extra,
                texture=name + ".png",
            )
        )
    if rec["effects"] != components:
        raise ValueError("Check timing and playback contract")
    trail = dict(
        texture="wreck_curls.png",
        grid=[2, 2],
        tile_px=256,
        pivot_uv=[0.5, 0.5],
        alpha="straight",
        colour="linear",
    )
    surface = dict(
        texture="oxide.png",
        size_px=512,
        colour="linear",
        tile_m=2.8,
        channels=["value", "roughness", "height", "unused"],
    )
    if rec["trail"] != trail or rec["surface"] != surface:
        raise ValueError("Check texture channels")
    mask = sheet(path / "oxide.png", 1, 512)
    if not (mask[..., 3] == 255).all() or np.min(mask[..., :3].std(axis=(0, 1, 2))) < 1:
        raise ValueError("Incorrect mask")
    flame = sheet(path / "wreck_flame.png")
    oil = sheet(path / "wreck_plume.png")
    for suffix in ["rlt", "bbf"]:
        light = sheet(path / f"wreck_plume_{suffix}.png")
        if not np.array_equal(light[..., 3], oil[..., 3]):
            raise ValueError("Detached light")
        if np.min(light[..., :3].std(axis=(1, 2))) < 1:
            raise ValueError("Flat lighting")
    report = {
        "flame": validate(flame),
        "plume": validate(oil),
        "trail": validate(sheet(path / "wreck_curls.png", 2), False),
    }
    colour = srgb(oil[oil[..., 3] > 127, :3].astype("f") / 255)
    report["linear_mean"] = round(float(colour.mean()), 7)
    report["linear_rgb"] = [round(float(c), 6) for c in colour.mean(axis=0)]
    if abs(report["linear_mean"] - 0.0048) > 0.00025:
        raise ValueError("Check oil tint calibration")
    return report


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    old = control(folder.parent)
    print("Previous flame", alpha_stats(sheet(old / "building_fire.png")))
    print("Previous oil", alpha_stats(sheet(old / "oil_column.png")))
    print(json.dumps(verify(folder, sys.argv[2:] != ["candidate"]), indent=2))
