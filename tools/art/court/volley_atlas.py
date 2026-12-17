"""Four brief emissions from one animated volume each. No engine dependencies."""

from hashlib import sha256
from operator import index
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

from combat_atlas import png, smooth

HERE = Path(__file__).resolve().parent
OLD = "4d0fc982f724f4d95d845917579d11176d6f571a82447b2642b0dc6a2321d399"
TILE = 128
TIME = 0.24
PIVOT = (0.5, 0.9609375)
PULSES = (744, 510, 180, 350)
NAME = "volley.png"


def phase(variant, age):
    if isinstance(variant, (bool, np.bool_)):
        raise ValueError("Flash variant")
    try:
        variant = index(variant)
    except TypeError as err:
        raise ValueError("Flash variant") from err
    if variant not in range(4) or not 0 <= age <= 1:
        raise ValueError("Flash phase")
    return 16 * variant + min(15, int(16 * age))


def impulse(seed, t):
    """Advect a narrow bright core and a cloud of irregular, cooling lobes."""
    rng = np.random.default_rng(seed)
    y, x = np.indices((TILE, TILE), dtype="f")
    u = (x + 0.5) / TILE - 0.5
    h = PIVOT[1] - (y + 0.5) / TILE
    grow = 0.58 + 0.42 * smooth(0, 0.20, t)
    scale = grow * (0.89 + 0.16 * rng.random())
    fade = 1 - smooth(0.06, 0.76, t)
    drift = t * 0.16
    lean = rng.uniform(-0.20, 0.20)
    # Project ellipsoids along the third axis. Near and far curls have
    # separate turbulence and occlude one another when integrated below.
    dz = 0.035
    field = np.zeros((19, TILE, TILE), "f")
    z = np.arange(-9, 10, dtype="f")[:, None, None] * dz
    for i in range(65):
        base = rng.uniform(0.12, 0.67)
        r = (0.023 + 0.061 * rng.random()) * (0.82 + 0.75 * t) * scale
        width = (0.025 + 0.202 * base) * scale
        angle = rng.uniform(0, np.pi * 2)
        x0 = width * np.sin(angle) + lean * base * scale
        z0 = width * np.cos(angle)
        y0 = base * scale + drift * (0.5 + base)
        weight = 0.32 + rng.random() * 0.91
        if i < 14:
            r *= 0.40
            y0 *= 1.13
        if i == 0:
            x0 = z0 = 0
            y0 = 0.205 * scale + drift * 0.37
            r = 0.068 * scale
            weight = 5.9
        dx = (u - x0 - (h - y0) * 0.62 * np.sin(angle)) / r
        dy = (h - y0) / (r * (1.19 + 1.0 * rng.random()))
        area = dx**2 + dy**2
        field += weight * np.exp(-area)[None] * np.exp(-(((z - z0) / r) ** 2))
    # An irregular interface, with the same random phases throughout the take.
    noise = np.zeros_like(field)
    for n in range(12):
        freq = 33 * 1.18**n
        a, b, c, d = rng.uniform(-1, 1, 4)
        noise += (
            np.sin(freq * (a * u + b * (h - drift) + c * z) + 4 * d) * 0.45 * (0.90**n)
        )
    density = np.maximum(0, field * (0.88 + 0.88 * noise) - 0.16)
    heat = 1 - np.exp(-0.96 * density)
    a = 1 - np.exp(-0.134 * density)
    coverage = np.zeros_like(u)
    temperature = np.zeros_like(u)
    for row, light in zip(a, heat, strict=True):
        temperature += light * row * (1 - coverage)
        coverage += row * (1 - coverage)
    warm = np.clip(temperature / np.maximum(coverage, 0.00001), 0, 1)
    guard = smooth(2, 9, np.minimum.reduce((x, y, TILE - 1 - x, TILE - 1 - y)))
    # Carry a narrow contact highlight down to the pivot.
    foot = smooth(-0.037, 0.152, h - 0.3 * abs(u))
    core = np.exp(-((u / 0.024) ** 2) - ((h - 0.08) / 0.136) ** 2)
    warm = np.maximum(warm, core**0.5)
    alpha = guard * (1 - (1 - coverage * foot) * (1 - core)) * fade
    value = 0.28 + 0.72 * fade
    rgb = np.stack(
        (0.59 + 0.41 * warm, 0.120 + 0.53 * warm**3, 0.010 + 0.23 * warm**6), axis=-1
    )
    rgba = np.dstack((rgb * value, alpha))
    rgba[alpha < 0.001] = 0
    return np.rint(255 * np.clip(rgba, 0, 1)).astype("u1")


def inspect(path):
    with Image.open(path) as image:
        if image.mode != "RGBA" or image.size != (8 * TILE, 8 * TILE):
            raise ValueError("Atlas dimensions")
        tiles = (
            np.asarray(image)
            .reshape(8, TILE, 8, TILE, 4)
            .transpose(0, 2, 1, 3, 4)
            .reshape(4, 16, TILE, TILE, 4)
        )
    a = tiles[..., 3]
    if (
        a[:, :, :3].any()
        or a[:, :, -3:].any()
        or a[:, :, :, :3].any()
        or a[:, :, :, -3:].any()
    ):
        raise ValueError("Bleed")
    if a[:, 12:].any() or np.any(a[:, :3].max(axis=(2, 3)) < 138):
        raise ValueError("Pulse or tail")
    return tiles


def record(path):
    inspect(path)
    return dict(
        texture=NAME,
        sha256=sha256(path.read_bytes()).hexdigest(),
        control_sha256=OLD,
        grid=[8, 8],
        tile=TILE,
        frames_per_variant=16,
        variants=4,
        duration_s=TIME,
        order="row-major top left",
        pivot=list(PIVOT),
        alpha="straight",
        colour="linear emissive",
        loop=False,
    )


def control_path(root):
    for parent in root.parents:
        if parent.name == "Court":
            path = parent / "Combat/Followup/Textures/flash_tank.png"
            if not path.is_file():
                raise FileNotFoundError(f"Missing #950 control at {path}")
            return path
    raise ValueError(
        "Place the private release under Saved/Court alongside Combat/Followup"
    )


def load(root):
    path = root / "Kit" / NAME
    expected = json.loads((HERE / "volley_atlas.json").read_bytes())
    if (
        record(path) != expected
        or json.loads(path.with_suffix(".json").read_bytes()) != expected
    ):
        raise ValueError("Unselected volley sheet")
    control = control_path(root)
    if sha256(control.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unselected control")
    with Image.open(control) as image:
        old = np.asarray(image).reshape(8, 256, 8, 256, 4).transpose(0, 2, 1, 3, 4)
    return old.reshape(64, 256, 256, 4), inspect(path).reshape(64, TILE, TILE, 4)


if __name__ == "__main__":
    mode, directory = sys.argv[1:]
    root = Path(directory).resolve(strict=True)
    if mode == "candidate":
        folder = root / "Kit"
        folder.mkdir()
        path = folder / NAME
        cells = np.stack([impulse(seed, f / 15) for seed in PULSES for f in range(16)])
        png(
            path,
            cells.reshape(8, 8, TILE, TILE, 4)
            .transpose(0, 2, 1, 3, 4)
            .reshape(TILE * 8, TILE * 8, 4),
        )
        path.with_suffix(".json").write_text(
            json.dumps(record(path), indent=2) + "\n", encoding="utf8", newline="\n"
        )
    elif mode == "verify":
        load(root)
    else:
        raise ValueError(mode)
