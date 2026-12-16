"""Matched staging render. World positions in metres and lighting in linear RGB."""

import json
from pathlib import Path
import sys
from math import sin, cos, ceil, floor
import numpy as np
from PIL import Image

from deck_check import control, verify, sheet, srgb
from deck_fire import WIDTH, HEIGHT, HEIGHTS

COUNT = 128
SECONDS = 5
VIEWS = tuple(s + str(h) for s in ("day", "dusk") for h in HEIGHTS)
LOOKS = ("old", "new")
WIND = np.array([-1.23, 3.8, 0.0])
UP = np.array([0.0, 0.0, 1.0])
PIVOT = 246 / 256


def norm(v):
    return v / np.linalg.norm(v)


def view_matrix(rec):
    basis = np.asarray(rec["matrix"])[:3, :3]
    if basis.shape != (3, 3) or not np.allclose(
        basis.T @ basis, np.eye(3), atol=0.00001
    ):
        raise ValueError("Bad camera")
    return basis.T


def frame_phase(index):
    if index not in range(COUNT):
        raise ValueError(index)
    return index % 64, (index + 32) % 64, index // 2


def weights(sun, right, up, back):
    r, t, f = norm(sun) @ np.array([right, up, back]).T
    return np.maximum([r, -r, t, -t, -f, f], 0).astype("f") ** 2


def mip(rgba, limit):
    # Integrate premultiplied light over the pixel footprint.
    rgba[..., :3] *= rgba[..., 3:]
    while rgba.shape[1] > limit:
        n = rgba.shape[1] // 2
        rgba = rgba.reshape(-1, n, 2, n, 2, 4).mean(axis=(2, 4))
    return rgba


def shade(take, court, root):
    if take not in LOOKS:
        raise ValueError(take)
    newer = take == "new"
    path = root / "Kit/Textures" if newer else control(root)
    name = "wreck_plume" if newer else "oil_column"
    fire = (
        sheet(path / ("wreck_flame.png" if newer else "building_fire.png")).astype("f")
        / 255
    )
    # Same camera response, colour and foot taper in both takes.
    fire[..., :3] *= [2.36, 1.85, 1.29]
    fire[..., 3] *= np.clip((255.5 - np.arange(256)) / 32, 0, 1)[:, None]
    smoke = sheet(path / (name + ".png")).astype("f") / 255
    smoke[..., :3] = srgb(smoke[..., :3])
    w = weights(court.sun, court.right, court.up, court.back)
    scattered = np.zeros_like(smoke[..., 0])
    for sub, weight in zip(("_rlt", "_bbf"), (w[:3], w[3:]), strict=True):
        light = sheet(path / (name + sub + ".png"))
        for i, c in enumerate(weight):
            scattered += light[..., i] * (c / 255)
    smoke[..., :3] *= (0.92 + 11 * scattered[..., None]) * (0.14 if court.night else 1)
    smoke[..., 3] *= 0.93
    if newer:
        heat = np.exp(-(((np.arange(256) - 217) / 28.0) ** 2))
        smoke[..., :3] += heat[None, :, None, None] * np.array([0.064, 0.015, 0.003])
    trail = (
        sheet(path / "wreck_curls.png", 2)
        if newer
        else sheet(root / "control.png", 2, 128)
    )
    trail = trail.astype("f") / 255
    trail[..., :3] *= np.array([0.047, 0.045, 0.043]) * (
        (0.039 if court.night else 0.205) if newer else (0.14 if court.night else 1)
    )
    if newer:
        trail[..., 3] = 1 - (1 - trail[..., 3]) ** 2.65
    large = court.h == 40
    return (
        mip(fire, 128 if large else 64),
        mip(smoke, 256 if large else 128),
        mip(trail, 128 if large else 64),
    )


def curve(linear):
    x = np.maximum(0, linear)
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    return np.rint(255 * np.clip(1.055 * y ** (1 / 2.4) - 0.055, 0, 1)).astype(np.uint8)


def fetch(tile, u, v):
    n = tile.shape[0]
    x, y = np.clip(n * u - 0.5, 0, n - 1.001), np.clip(n * v - 0.5, 0, n - 1.001)
    i, j = x.astype("i"), y.astype("i")
    a, b = (x - i).astype("f")[..., None], (y - j).astype("f")[..., None]
    return (1 - b) * ((1 - a) * tile[j, i] + a * tile[j, i + 1]) + b * (
        (1 - a) * tile[j + 1, i] + a * tile[j + 1, i + 1]
    )


def fog(depth, plane, soft):
    return np.clip((depth - plane) / soft, 0, 1)


def smoke_origin(centre, smoke, new):
    return 0.75 * centre + 0.25 * smoke if new else centre + 0.6 * UP


def knots(source, right, t, new, end=5.0):
    # Deterministic pre-roll. Old and revised have the same particle count.
    rng = np.random.default_rng(916)
    for born in np.arange(-11.0, end, 0.4):
        jitter = rng.uniform(-0.6, 0.6, 3)
        jitter[2] = 0
        i = rng.integers(4)
        phi = rng.uniform(-3.0, 3.0)
        size, life = rng.uniform(0.8, 1.2, 2)
        age = t - born
        f = age / (9 * life)
        if not 0 < f < 1:
            continue
        point = source + (age + (0.58 if new else 1.2)) * (UP * 6 + WIND) + jitter
        if new:
            point += right * (0.53 * sin(2 * age + t) + 0.22 * sin(4 * age - 2 * t))
        opacity = (
            (0.94 if new else 0.55)
            * min(f / (0.057 if new else 0.08), 1)
            * (1 - f) ** (1.91 if new else 1.18)
        )
        yield (
            point,
            i,
            ((8.38 + 11.2 * f) if new else (2 + 3.2 * f)) * size,
            opacity,
            phi + 0.19 * age,
        )


class Court:
    def __init__(self, root, view):
        if view not in VIEWS:
            raise ValueError(view)
        folder = root / view
        rec = json.loads((folder / "scene.json").read_bytes())
        self.night = view.startswith("dusk")
        self.h = rec["height"]
        if (
            self.h not in HEIGHTS
            or rec["sky"] not in ("sun", "dusk")
            or rec["presentation_only"] is not True
            or view != ("dusk" if rec["sky"] == "dusk" else "day") + str(self.h)
            or rec["width"] != WIDTH
        ):
            raise ValueError("Mismatched basis")
        self.right, self.up, self.back = view_matrix(rec)
        self.eye = np.asarray(rec["eye"])
        self.sun = np.asarray(rec["sun"])
        self.focal = rec["lens"] * WIDTH / 36
        self.sources = np.asarray(rec["sources"])
        self.smoke = np.asarray(rec["smoke"])
        for data, shape in [
            (self.eye, (3,)),
            (self.sun, (3,)),
            (self.sources, (2, 3)),
            (self.smoke, (3,)),
        ]:
            if data.shape != shape or not np.isfinite(data).all():
                raise ValueError("Invalid scene point")
        if not 0 < self.focal < 1e4 or np.linalg.norm(self.sun) < 1.0e-5:
            raise ValueError("Invalid light or lens")
        self.exposure = np.array(
            [2.26, 2.64, 3.46] if self.night else [1.3, 1.36, 1.4], dtype="f"
        )

        def pixels(name, channels):
            a = np.load(folder / (name + ".npy"), allow_pickle=False)
            if a.shape != (HEIGHT, WIDTH, *channels) or not np.isfinite(a).all():
                raise ValueError(name)
            return a

        self.cold = pixels("coldImage", (3,))
        delta = pixels("litImage", (3,)) - self.cold
        # Smoothly limit the noisy indirect-light difference to the street.
        x, y = np.arange(WIDTH) - WIDTH // 2, np.arange(HEIGHT) - HEIGHT // 2
        metres = np.linalg.norm(self.eye - self.sources.mean(axis=0)) / self.focal
        if metres <= 18 / HEIGHT:
            raise ValueError("Framing too tight for the light pass")
        distance = np.hypot(x[None, :], y[:, None]) * metres
        self.lit = delta * np.clip((9 - distance) / 4, 0, 1)[..., None].astype("f")
        # The Cycles Z pass from these perspective cameras already stores
        # forward-axis depth. Do not convert from ray length a second time.
        self.depth = pixels("coldDepth", ())
        self.base = curve(self.cold * self.exposure)
        self.radius = ceil(9 / metres)
        # Screen tangent of the same world-space flow used to advect the knots.
        drift = 6 * UP + WIND
        self.angle = np.arctan2(self.right @ drift, self.up @ drift)

    def project(self, p):
        v = p - self.eye
        z = -v @ self.back
        if z <= 0:
            raise ValueError("Behind camera")
        s = self.focal / z
        return (
            WIDTH * 0.5 + (v @ self.right) * s,
            HEIGHT * 0.5 - (v @ self.up) * s,
            z,
            s,
        )

    def layer(
        self, point, tile, size, alpha=1.0, pivot=PIVOT, turn=0.0, soft=0.16, push=False
    ):
        # Intersect the view rays with the camera-facing plane through point.
        if push:
            point = point + norm(self.eye - point) * size * 0.5
        x, y, z, scale = self.project(point)
        side = size * scale
        c, s = cos(turn), sin(turn)
        x += side * s * (pivot - 0.5)
        y -= side * c * (pivot - 0.5)
        r = 0.5 * side * (abs(c) + abs(s))
        a, b = max(0, floor(x - r)), min(WIDTH, ceil(x + r))
        d, e = max(0, floor(y - r)), min(HEIGHT, ceil(y + r))
        if a >= b or d >= e:
            return
        self.bounds.append((a, b, d, e))
        xx = ((np.arange(a, b, dtype="f") + 0.5 - x) / side)[None, :]
        yy = ((np.arange(d, e, dtype="f") + 0.5 - y) / side)[:, None]
        u = 0.5 + c * xx + s * yy
        v = 0.5 + c * yy - s * xx
        light = fetch(tile, u, v)
        mask = fog(self.depth[d:e, a:b], z, soft)
        if pivot == PIVOT and size < 5:
            self.foot += np.array(
                [light[..., 3].sum(), (light[..., 3] * (1 - mask)).sum()]
            )
        light *= (alpha * mask)[..., None]
        patch = self.rgb[d:e, a:b]
        patch *= 1 - light[..., 3:]
        patch += light[..., :3]

    def embers(self, t):
        # Sparse hot flecks in the updraft, culled at the wide camera.
        rng = np.random.default_rng(631)
        for start in np.arange(-1.5, 5.0, 0.09):
            life = rng.uniform(0.43, 1.28)
            jitter = rng.uniform(-0.41, 0.41, 3)
            speed = rng.uniform(2.8, 5.0)
            age = t - start
            if not 0 < age < life:
                continue
            f = age / life
            point = (
                self.sources[0]
                + jitter
                + 0.71 * UP
                + UP * speed * age
                + WIND * age * (0.16 + 0.48 * f)
            )
            point += self.right * (0.21 * sin(age * 8 + start * 6))
            x, y, z, _ = self.project(point)
            a, d = round(x) - 3, round(y) - 3
            if a < 0 or d < 0 or a + 7 > WIDTH or d + 7 > HEIGHT:
                continue
            area = np.s_[d : d + 7, a : a + 7]
            u = np.arange(a, a + 7, dtype="f") + 0.5 - x
            v = np.arange(d, d + 7, dtype="f") + 0.5 - y
            pulse = np.exp(
                -((u[None, :] + 0.27 * v[:, None]) ** 2 / 0.34 + v[:, None] ** 2 / 1.29)
            )
            pulse *= sin(f * np.pi) ** 1.2 * fog(self.depth[area], z, 0.1)
            self.rgb[area] += pulse[..., None] * np.array([1.34, 0.228, 0.018])
            self.bounds.append((a, a + 7, d, d + 7))

    def render(self, index, take, maps):
        first, second, k = frame_phase(index)
        if take not in LOOKS:
            raise ValueError(take)
        new = take == "new"
        fire, plume, trail = maps
        energy = (fire[first, ..., 3].mean() + 0.53 * fire[second, ..., 3].mean()) / (
            1.53 * fire[..., 3].mean()
        )
        self.rgb = self.cold.copy()
        self.foot = np.zeros(2)
        r = self.radius
        x, y = WIDTH // 2, HEIGHT // 2
        self.bounds = [(x - r, x + r, y - r, y + r)]
        area = np.s_[y - r : y + r, x - r : x + r]
        self.rgb[area] += self.lit[area] * (1.39 * energy**1.68 if new else 0.54)
        centre = self.sources.mean(axis=0)
        source = smoke_origin(centre, self.smoke, new)
        t = index * SECONDS / COUNT
        for point, i, size, opacity, turn in knots(source, self.right, t, new):
            self.layer(point, trail[i], size, opacity, 0.5, turn, 0.4)
        self.layer(source, plume[k], 12, turn=self.angle, soft=0.4, push=not new)
        if new:
            # The near socket is in front. Do not push either through steel.
            parts = [
                (p, fire[j, :, ::flip], size)
                for p, j, flip, size in zip(
                    self.sources, (first, second), (1, -1), (3.92, 1.96), strict=True
                )
            ]
        else:
            parts = [
                (centre + [-0.6, 0.3, -0.4], fire[first], 3.5),
                (centre + [0.7, -0.4, -0.4], fire[second], 2.8),
            ]
        for pos, tile, size in sorted(
            parts, key=lambda q: self.project(q[0])[2], reverse=True
        ):
            if new:
                pos = pos - 0.115 * UP
            self.layer(
                pos,
                tile,
                size,
                turn=self.angle * (0.27 if size > 3 else 0.48) if new else 0,
                soft=0.16 if new else 0.4,
                push=not new,
            )
        if new and self.h == 40:
            self.embers(t)
        a, b, d, e = zip(*self.bounds)
        roi = np.s_[min(d) : max(e), min(a) : max(b)]
        frame = self.base.copy()
        frame[roi] = curve(self.rgb[roi] * self.exposure)
        return frame, float(self.foot[1] / self.foot[0]), float(energy)


if __name__ == "__main__":
    root, view, n = sys.argv[1:]
    root = Path(root).resolve()
    verify(root / "Kit")
    camera = Court(root, view)
    for take in LOOKS:
        maps = shade(take, camera, root)
        pixels, cut, energy = camera.render(int(n), take, maps)
        print(take, cut, energy)
        Image.fromarray(pixels).save(root / f"{view}_{take}.png")
