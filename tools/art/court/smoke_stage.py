"""Carry rising smoke and its shadow across the same Brodek Vale plates."""

import json
from math import sin
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from deck_draw import UP, WIND, norm, smoke_origin
from deck_fire import digest, HERE, HEIGHTS
from fire_study import Volume
from runoff_film import encode
from runoff_stage import contact, levels, SECONDS
from runoff import ramp
from smoke_light import load, light, lower

FLOW = UP * 5.2 + WIND
ACROSS = norm(np.cross(WIND, UP))


def emissions():
    # The reviewed ten-second take includes eleven seconds of pre-roll.
    # Fix the random draw for each birth before any age or visibility test.
    if SECONDS != 10:
        raise ValueError("Recheck smoke schedule against the new take")
    rng = np.random.Generator(np.random.PCG64(916))
    for born in np.arange(-11.0, 10.0, 0.4):
        jitter = rng.uniform(-0.6, 0.6, 3)
        jitter[2] = 0
        k = rng.integers(4)
        angle = rng.uniform(-3.0, 3.0)
        scale, life = rng.uniform(0.8, 1.2, 2)
        yield born, jitter, k, angle, scale, life


EMISSIONS = tuple(emissions())


def packets(source, t, wet):
    for born, jitter, k, angle, scale, life in EMISSIONS:
        age = t - born
        f = age / (9 * life)
        if not 0 < f < 1:
            continue
        power = levels(born, wet)[2] * (1 - ramp(7.48, 9.48, t))
        if power <= 0:
            continue
        # Eddies travel with the plume. Broader folds make the crown lean
        # away from the dense foot without moving the attachment.
        weave = (0.45 + 2.3 * f) * sin(1.29 * age - 0.8 * t) + (0.29 + 0.71 * f) * sin(
            3.21 * age + 0.77 * t
        )
        p = source + (0.58 + age) * FLOW + jitter + ACROSS * weave
        turn = angle + (0.24 if k % 2 else -0.26) * age
        size = (8.44 + 12.3 * f) * scale
        opacity = 0.919 * power * min(f / 0.047, 1) * (1 - f) ** 1.32
        yield p, k, f, size, opacity, turn


def shadow(x, y, z, c, radius):
    # Approximate extinction over a soft radius along the ray toward the sun.
    r2 = ((x - c[0]) ** 2 + (y - c[1]) ** 2) / (radius * radius)
    front = ramp(-0.5, 0.5, (c[2] - z) / radius)
    return np.maximum(0, 1 - r2) ** 3 * front


class Receivers:
    def __init__(self, c, source, solar):
        if (
            solar.shape != c.cold.shape
            or not np.isfinite(solar).all()
            or np.any(solar < 0)
            or np.any(solar > np.maximum(0, c.cold))
        ):
            raise ValueError("Sunlight plate")
        if not np.isfinite(c.sun).all() or np.linalg.norm(np.cross(FLOW, c.sun)) < 1e-6:
            raise ValueError("Degenerate sun projection")
        sun = norm(c.sun)
        x = norm(np.cross(FLOW, sun))
        y = np.cross(sun, x)
        self.axes = np.stack([x, y, sun], axis=1)
        self.source = source
        # Sort receivers by distance up the projected plume. Only inspect
        # rows inside the support of each smoke pocket.
        iy, ix = np.nonzero(solar.max(axis=2) > 0)
        pos = contact(c, ix, iy, c.depth[iy, ix])
        v = (pos - source) @ self.axes
        order = np.argsort(v[:, 1], kind="stable")
        self.x, self.y, self.z = v[order].T.astype("f")
        self.indices = (iy[order], ix[order])
        self.solar = solar[self.indices]

    def apply(self, cam, bodies):
        if not bodies:
            return
        optical = np.zeros_like(self.x)
        for p, radius, power in bodies:
            centre = ((p - self.source) @ self.axes).astype("f")
            a, b = self.y.searchsorted([centre[1] - radius, centre[1] + radius])
            optical[a:b] += power * shadow(
                self.x[a:b], self.y[a:b], self.z[a:b], centre, radius
            )
        lit = np.flatnonzero(optical > 0)
        if not len(lit):
            return
        y, x = (v[lit] for v in self.indices)
        cam.rgb[y, x] -= self.solar[lit] * (-np.expm1(-optical[lit]))[:, None]
        cam.bounds.append(
            (int(x.min()), int(x.max()) + 1, int(y.min()), int(y.max()) + 1)
        )


def registration(root, h):
    if h not in HEIGHTS:
        raise ValueError("Camera height")
    folder = root.parent / "Runoff" / f"day{h}"
    return {
        p.name: digest(p)
        for p in [
            folder / "scene.json",
            folder / "coldImage.npy",
            folder / "coldDepth.npy",
            root / f"day{h}" / "sun.npy",
        ]
    }


def check_plate(root, h):
    if json.loads((HERE / "smoke_sun.json").read_bytes())[str(h)] != registration(
        root, h
    ):
        raise ValueError("Changed sun or street basis")


class Drift(Volume):
    def __init__(self, root, h):
        check_plate(root, h)
        super().__init__(root.parent / "Volume", h)
        self.field = load(root, h)
        self.plume = lower(root.parent / "WreckFire/Kit/Textures", self)
        self.origin = smoke_origin(self.sources.mean(axis=0), self.smoke, True)
        self.sunlight = Receivers(
            self, self.origin, np.load(root / f"day{h}" / "sun.npy")
        )

    def base_pass(self, t, wet):
        super().base_pass(t, wet)
        self.clouds = list(packets(self.origin, t, wet))
        bodies = [(p, 0.46 * size, 1.32 * a) for p, _, _, size, a, _ in self.clouds]
        base = levels(t, wet)[2]
        if base:
            bodies.append((self.origin + 0.32 * FLOW, 2.43, 0.98 * base))
        self.sunlight.apply(self, bodies)

    def trail_pass(self, source, t, wet):
        for p, k, f, size, opacity, turn in self.clouds:
            tile = light(self.field, k, f, self, turn)
            self.layer(p, tile, size, opacity, 0.5, turn, 0.4)


if __name__ == "__main__":
    mode, arg, height, *args = sys.argv[1:]
    root = Path(arg).resolve(strict=True)
    h = int(height)
    if mode == "registration":
        print(json.dumps({str(h): registration(root, h)}, indent=2))
    elif mode == "encode":
        take, ff = args
        encode(root, h, take, ff, scene=Drift)
    elif mode == "frames":
        c = Drift(root, h)
        for i in map(int, args):
            Image.fromarray(c.draw(i, "spill")).save(root / f"pilot{h}-{i}.png")
    else:
        raise ValueError(mode)
