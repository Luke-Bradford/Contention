"""Low, wind-rolled screening smoke. CPU density volume and six directional light maps."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from combat_atlas import N, X, Y, bilinear, png, project, smooth

NAME = "screen_smoke"
FRAMES = 64
LAYERS = ("", "_rlt", "_bbf")
SECONDS = 5.0  # the screen player stretches a grey clip by 2
FOOT = 246


def lattice(rng, size):
    """Wrap all three dimensions, with one extra sample at each end for interpolation."""
    return np.pad(rng.standard_normal((size,) * 3, dtype=np.float32), (0, 1), mode="wrap")


def noise(table, x, y, z):
    n = len(table) - 1

    def pair(t):
        v = t % n
        k = np.minimum(v.astype(np.int32), n - 1)
        f = v - k.astype(np.float32)
        return k, f * f * (3 - 2 * f)

    i, u = pair(x)
    j, v = pair(y)
    k, w = pair(z)
    a = k + (n + 1) * (j + (n + 1) * i)
    flat = table.ravel()

    def layer(start):
        b = start + n + 1
        return (1 - v) * ((1 - w) * flat[start] + w * flat[start + 1]) + v * (
            (1 - w) * flat[b] + w * flat[b + 1]
        )

    return (1 - u) * layer(a) + u * layer(a + (n + 1) ** 2)


class Bank:
    """Coordinates are fractions of the billboard width. The viewer looks along +Y."""

    def __init__(self, res=112):
        if res < 32 or res % 8:
            raise ValueError("Use a multiple of eight at least 32")
        self.res = res
        axis = (np.arange(res, dtype=np.float32) + 0.5) / res
        self.x, self.y, self.z = np.ix_(axis - 0.5, axis[: res * 5 // 8] - 0.3125, axis[: res * 7 // 8])
        rng = np.random.default_rng(1220)
        self.tables = [lattice(rng, n) for n in (3, 4, 7, 13, 23)]

    def density(self, phase):
        # Advect each volume by one full period. The shear and two transverse
        # displacements close on the same phase, including their velocities.
        x, y, z = self.x, self.y, self.z
        t = phase % 1
        a = np.float32(t * 2 * np.pi)

        def flow(index, u, v, w, period):
            grid = self.tables[index]
            scale = (len(grid) - 1) / period
            return noise(grid, (u - period * t) * scale, v * scale, w * scale)

        eddy = flow(0, x - 0.19 * z, y + 0.037 * np.sin(a), z + 0.024 * np.cos(a), 0.69)
        cross = flow(1, x + 0.11 * y, y - 0.033 * np.cos(a), z - 0.038 * np.sin(a), 0.52)
        # Lower air moves less. Roll fine smoke around the bigger billows.
        u = x + 0.052 * cross + 0.062 * z * np.cos(13 * x - a)
        v = y + 0.041 * eddy + 0.031 * np.sin(10 * z - a)
        w = z + 0.045 * eddy + 0.025 * np.sin(16 * x - a + cross)
        folds = flow(2, u - 0.27 * z, v, w, 0.47)
        rags = flow(3, u - 0.022 * folds, v + 0.027 * cross, w + 0.016 * folds, 0.42)
        fibres = flow(4, u + 0.009 * rags, v, w - 0.018 * folds, 0.31)
        # A broad bank under a turbulent crown, with loose wisps peeling off.
        crest = 0.46 + 0.073 * np.sin(10 * x - 1.2 * y - a) + 0.036 * np.sin(24 * x - 2 * a + 4 * y)
        width = 0.354 + 0.039 * np.sin(16 * y + 5 * z - a)
        side = x - 0.09 * (z - 0.15) + 0.034 * cross + 0.032 * folds
        r2 = (
            (side / width) ** 2
            + ((y + 0.033 * eddy) / 0.235) ** 2
            + ((z - 0.271) / (0.189 + 0.355 * crest)) ** 2
        )
        texture = 0.38 * eddy + 0.26 * cross + 0.43 * folds + 0.27 * rags + 0.16 * fibres
        body = smooth(-0.38, 0.68, 1.0 - r2 + 1.08 * texture)
        strand = smooth(0.26, 0.98, 0.53 * texture + 0.28 * folds + 0.09 * fibres)
        field = body * (0.79 + 0.28 * np.tanh(texture)) + 0.18 * strand * smooth(2.1, 0.93, r2)
        # Keep a feathered border within the gameplay clip's maximum reach.
        foot = 0.132 * (x / 0.35) ** 2 + 0.065 * folds + 0.051 * cross + 0.033 * rags
        low = smooth(foot - 0.048, foot + 0.134, z) * smooth(0, 0.161, z)
        return (
            field
            * smooth(0.44, 0.32, np.abs(x))
            * smooth(0.311, 0.253, np.abs(y))
            * low
            * smooth(0.79, 0.53, z)
        ).astype(np.float32)

    def tile(self, index):
        # project returns alpha, right, left, above, below, behind and front.
        radiance = project(self.density(index / FRAMES), None, 5.83 / self.res)
        raw = bilinear(radiance, (X + 0.5) * (self.res / N) - 0.5, (FOOT - Y - 0.5) * (self.res / N) - 0.5)
        strength = raw[:, :, 0] * smooth(FOOT + 2, FOOT - 8, Y) * smooth(16, 39, Y)
        alpha = np.rint(255 * np.clip(strength, 0, 1)).astype("uint8")
        # Keep the base neutral. The book material already applies six-way
        # light and receives the scene's volumetric lighting.
        albedo = (
            0.041
            + 0.021 * (raw[:, :, 3] - 0.5)
            - 0.004 * strength
            + 0.014 * (raw[:, :, 6] - 0.5)
            + 0.009 * np.clip((FOOT - Y) / N - 0.26, -0.3, 0.4)
        )[:, :, None]
        srgb = 1.055 * (albedo * np.array([1.01, 1.0, 0.985], dtype="f")) ** (1 / 2.4) - 0.055

        def rgba(rgb):
            colour = np.rint(255 * np.clip(rgb, 0, 1)).astype("uint8")
            return np.dstack((colour, alpha))

        return rgba(srgb), rgba(raw[:, :, 1:4]), rgba(raw[:, :, 4:7])


def export(folder):
    bank = Bank()
    if bank.res != 112:
        raise ValueError("Only 112 samples across the screen are calibrated for export")
    textures = folder / "Textures"
    folder.mkdir()
    textures.mkdir()
    sheets = [np.empty((8 * N, 8 * N, 4), dtype="uint8") for _ in LAYERS]
    for i in range(FRAMES):
        y, x = divmod(i, 8)
        for sheet, tile in zip(sheets, bank.tile(i), strict=True):
            sheet[y * N : (y + 1) * N, x * N : (x + 1) * N] = tile
    hashes = {}
    for sheet, suffix in zip(sheets, LAYERS, strict=True):
        file = textures / (NAME + suffix + ".png")
        png(file, sheet)
        hashes[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    clip = dict(
        name=NAME,
        duration_s=SECONDS,
        loop=True,
        frames=FRAMES,
        grid=[8, 8],
        tile_px=N,
        pivot_uv=[0.5, FOOT / N],
        alpha="straight",
        order="row-major top left",
        colour="sRGB",
        data_linear=[NAME + s + ".png" for s in LAYERS[1:]],
        texture=NAME + ".png",
    )
    (folder / "screen.json").write_text(
        json.dumps(dict(effects=[clip], sha256=hashes), indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
