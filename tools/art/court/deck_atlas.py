"""Project the fire and oil solves through their depth into two game loops."""

from pathlib import Path
import sys
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_atlas import (
    N,
    X,
    Y,
    png,
    project,
    optical_depth,
    turbulence,
    smooth,
    bilinear,
)
from deck_gas import SETUP
from deck_fire import digest

LAYERS = {"flame": ("wreck_flame", 2.5), "plume": ("wreck_plume", 5.0)}
TILE = 64
CROSS = 16
RIM = smooth(6, 18, np.minimum.reduce((X, Y, 255 - X, 255 - Y)))


def frames(layer, index):
    if layer not in SETUP or index not in range(TILE):
        raise ValueError("Frame index")
    last = SETUP[layer][-1]
    weight = smooth(TILE - CROSS, TILE, index)
    yield last - TILE + 1 + index, 1 - weight
    if weight:
        yield last - 2 * TILE + 1 + index, weight


def load(folder, kind, frame):
    import openvdb

    shape, spacing, _, _ = SETUP[kind]
    path = folder / kind / "data" / f"fluid_data_{frame:04}.vdb"

    def field(name):
        g = openvdb.read(str(path), name)
        if not np.allclose(g.transform.voxelSize(), spacing):
            raise ValueError("Voxel scale")
        lo, hi = g.evalActiveVoxelBoundingBox()
        if min(lo) < 0 or np.any(np.array(hi) >= shape):
            raise ValueError(f"Grid outside domain {hi} vs {shape}")
        data = np.zeros(shape, dtype="f")
        g.copyToArray(data)
        if not np.isfinite(data).all() or data.min() < 0 or not data.any():
            raise ValueError(path)
        return data

    density = field("density")
    return density, field("flame") if kind == "flame" else None


def fire_tile(density, flame, phase):
    # Radiance falls most quickly behind the soot in front of the hot gas.
    front = optical_depth(density * 0.057, 1)
    integral = (np.power(flame, 1.82) * np.exp(-front)).sum(1).T
    p, q, grain = turbulence(phase, 706)
    x = (X + 0.5 - 128) / N
    lift = (246 - Y - 0.5) / N
    # Bring the two uneven patches at the foot into view, preserving the gap.
    # Hot eddies stretch upward, with the smaller tongues breaking up first.
    fine = np.clip(0.46 + lift * 2.35, 0, 1.52)
    # Crop in voxels around the centre line and inlet plane. The visible
    # window is an art choice, independent of the domain's headroom.
    centre = (SETUP["flame"][0][0] - 1) * 0.5
    inlet, width, rise = 11.7, 92, 34
    u = centre + width * x + fine * (1.23 * p + 0.52 * grain)
    v = inlet + rise * lift + fine * (1.87 * q - 0.76 * grain) + 1.5 * p
    heat = bilinear(integral, u, v)
    heat *= np.exp(0.61 * grain - 0.32 * q - 0.16 * p)
    heat *= 1 - smooth(0.71, 0.91, lift + 0.018 * p)
    # The optical edge is well inside the tile even without a renderer mask.
    lower = smooth(
        -0.031,
        0.091,
        lift
        + 0.056 * p
        + 0.029 * grain
        - 0.39 * x * x
        + 0.016 * np.sin(35 * x + 3 * p),
    )
    hot = heat**0.92
    a = -np.expm1(-hot * 0.73) * lower * RIM
    amber = smooth(0.1, 4.6, hot)
    core = smooth(3.4, 11.0, hot)
    rgb = np.stack(
        (
            0.32 + 0.68 * smooth(0, 1.32, hot),
            0.011 + 0.225 * amber + 0.335 * core,
            0.003 + 0.014 * amber + 0.124 * core,
        ),
        -1,
    )
    return {"": rgb}, a


def plume_tile(density, phase):
    # Integrate all six source directions in the same volume and depth order.
    packed = project(density, None, 0.139)
    p, q, grain = turbulence(phase, 907)
    x = (X + 0.5 - 128) / N
    z = (246 - Y - 0.5) / N
    u = 63.5 + 169 * x + (2.4 * p + 0.63 * grain) * smooth(-0.13, 0.44, z)
    v = 12.8 + 93 * z + 2.25 * q + 1.17 * grain
    data = bilinear(packed, u, v)
    a = np.clip(data[..., 0] * (1 + 0.19 * grain), 0, 1)
    a *= smooth(-0.032, 0.14, z + 0.028 * q) * (
        1 - smooth(0.63, 0.91, z + 0.038 * grain)
    )
    a *= 1 - smooth(0.30, 0.435, abs(x) + 0.018 * p)
    a *= RIM
    light = np.clip(data[..., 1:] * (1 + 0.19 * grain[..., None]), 0, 1)
    # Keep the atlas in the same range as the engine's oil tint calibration.
    colour = (
        0.948
        * (0.037 + 0.038 * light[..., 2] + 0.018 * light[..., 1] + 0.017 * grain)[
            ..., None
        ]
        * np.array([1.11, 1.0, 0.94])
    )
    return {"": colour, "_rlt": light[..., :3], "_bbf": light[..., 3:]}, a


def render(folder, layer, index):
    total = np.zeros((N, N), dtype="f")
    planes = {}
    for k, weight in frames(layer, index):
        d, f = load(folder, layer, k)
        phase = (k - SETUP[layer][-1] + TILE + CROSS - 1) / TILE
        rgb, a = fire_tile(d, f, phase) if layer == "flame" else plume_tile(d, phase)
        total += a * weight
        for name, col in rgb.items():
            planes.setdefault(name, np.zeros((N, N, 3), dtype="f"))
            planes[name] += col * (a * weight)[..., None]
    return {
        name: np.dstack((col / np.maximum(total[..., None], 1.0e-7), total))
        for name, col in planes.items()
    }


def billows(folder):
    # Four knots lifted from different parts of the resolved column. The
    # upper trail keeps the existing four-cell format and can share a draw.
    atlas = np.zeros((N * 2, N * 2, 4), np.uint8)
    for i, (frame, cx, cz, radius) in enumerate(
        [(57, 62, 43, 34), (73, 74, 55, 36), (96, 62, 53, 39), (121, 73, 61, 43)]
    ):
        d, _ = load(folder, "plume", frame)
        u, v, w = np.ogrid[: d.shape[0], : d.shape[1], : d.shape[2]]
        distance = np.sqrt((u - cx) ** 2 + (v - 57) ** 2 + (w - cz) ** 2)
        d *= 1 - smooth(radius * 0.51, radius, distance)
        gas = project(d, None, 0.096)
        p, q, g = turbulence(i / 4, 1065 + i)
        x = (X + 0.5 - N * 0.5) * (radius * 2.23 / N)
        z = (N * 0.5 - Y - 0.5) * (radius * 2.23 / N)
        value = bilinear(gas, x + cx + 3.67 * p, z + cz + 3.19 * q)
        shade = np.clip(
            0.36 + 0.59 * value[..., 3] + 0.28 * value[..., 1] + 0.139 * g, 0.16, 1.0
        )
        alpha = np.clip(value[..., 0] * (1.14 + 0.41 * g) - 0.125, 0, 1) * RIM
        tile = np.stack([shade, shade, shade, alpha], -1)
        a, b = divmod(i, 2)
        atlas[a * N : (a + 1) * N, b * N : (b + 1) * N] = np.rint(tile * 255).astype(
            np.uint8
        )
    return atlas


def package(folder, dest):
    textures = dest / "Textures"
    textures.mkdir(exist_ok=False, parents=True)
    pins = {}
    clips = []
    for layer, (name, seconds) in LAYERS.items():
        maps = {
            suffix: np.zeros((8 * N, 8 * N, 4), dtype=np.uint8)
            for suffix in ([""] if layer == "flame" else ["", "_rlt", "_bbf"])
        }
        for i in range(TILE):
            row, col = divmod(i, 8)
            arrays = render(folder, layer, i)
            if set(arrays) != set(maps):
                raise ValueError("Missing map")
            for suffix, data in arrays.items():
                if not np.isfinite(data).all():
                    raise ValueError("Not finite")
                maps[suffix][row * N : (row + 1) * N, col * N : (col + 1) * N] = (
                    np.rint(255 * np.clip(data, 0, 1)).astype("uint8")
                )
            if i % 16 == 0:
                print(layer, i, flush=True)
        for suffix, pixels in maps.items():
            file = textures / (name + suffix + ".png")
            png(file, pixels)
            pins[file.name] = digest(file)
        clips.append(
            dict(
                name=name,
                duration_s=seconds,
                loop=True,
                frames=TILE,
                grid=[8, 8],
                tile_px=N,
                pivot_uv=[0.5, 246 / N],
                alpha="straight",
                order="row-major top left",
                colour="linear emissive" if layer == "flame" else "sRGB",
                data_linear=[name + k + ".png" for k in maps if k],
                texture=name + ".png",
            )
        )
    from deck_fire import checked, OXIDE

    checked(folder / "oxide.png", OXIDE)
    (textures / "oxide.png").write_bytes((folder / "oxide.png").read_bytes())
    pins["oxide.png"] = OXIDE
    png(textures / "wreck_curls.png", billows(folder))
    pins["wreck_curls.png"] = digest(textures / "wreck_curls.png")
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
    (dest / "wreck_fire.json").write_text(
        json.dumps(
            dict(effects=clips, trail=trail, surface=surface, sha256=pins), indent=2
        )
        + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    source, dest = sys.argv[sys.argv.index("--") + 1 :]
    package(Path(source).resolve(), Path(dest).resolve())
