"""Light and depth test the existing moving gas fields in the wider street take."""

from math import cos, sin
import numpy as np

from cooling_clock import CAB, SPILL, ease, heat
from junction_clock import FPS
from deck_draw import Court, fetch, fog
from fire_rays import Rays
from fire_volume import LENGTH, load as volume
from fire_ranges import limits
from smoke_light import light, load
from smoke_stage import shadow

# Rays uses a 1920 x 1080 principal point. Keep the native sensor pitch and
# translate the viewport without resampling the street depth or colour.
PAD = (320, 180)
STREET = np.s_[180:900, 320:1600]
WIND = np.array([0.6, 2.13, 0.0])


def puffs(f, origin, back):
    # Emission stops at the source. The last grey eddies leave on their own.
    rng = np.random.default_rng(73916)
    for born in range(199, 416, 6):
        side, drift, speed, rate, angle = rng.uniform(-1, 1, 5)
        k = int(rng.integers(4))
        age = (f - born) / FPS
        life = 3.16 + 0.60 * rate - 0.78 * ease(born, 368, 416)
        a = age / life
        if not 0 < a < 1:
            continue
        strength = ease(born, 193, 250) * (1 - ease(born, 340, 412))
        haze = ease(born, 324, 418)
        x = ease(born, 279, 387) * (0.44 + 0.25 * drift)
        attach = origin * (1 - x) + back * x
        velocity = 4.1 + speed * 0.7 - 1.26 * haze
        centre = attach + np.array([0.32 * side, 0.42 * drift, 1.14 + age * velocity])
        centre += WIND * (0.16 + age) * (0.48 + 0.84 * a)
        centre += (
            np.array([0.62, -0.35, 0.19])
            * (0.33 + a)
            * sin(age * 4.1 + side + f * 0.045)
        )
        diameter = (3.43 + 6.84 * a) * (1 + 0.21 * drift)
        opacity = strength * 0.97 * ease(a, 0, 0.15) * (1 - ease(a, 0.18, 1))
        turn = angle * 3.1 + age * (0.33 if k % 2 else -0.37)
        yield centre, k, a, diameter, opacity, turn, haze
        if 280 <= born <= 411:
            behind = origin + (back - origin) * (0.51 + 0.52 * ease(born, 277, 365))
            drifted = behind + np.array(
                [0.33 * drift, 0.25 * side, 0.51 + age * velocity * 0.86]
            )
            drifted += WIND * (0.1 + age) * (0.39 + 0.82 * a)
            thick = opacity * ease(born, 280, 327) * 0.67
            yield drifted, (k + 1) % 4, a, diameter * 0.8, thick, -turn, haze


class Plume:
    project = Court.project

    def __init__(self, root, view, matrix):
        self.eye, self.focal = view.eye, view.focal
        self.back, self.up, self.right = view.back, view.up, view.right
        self.sun, self.h = view.sun, view.height
        self.depth = np.zeros((1080, 1920), "f")
        self.field = load(root / "Drift", self.h)
        self.gas = volume(root / "Volume")
        self.bounds = limits(root / "Volume", self.gas)
        self.to_world = lambda p: (matrix @ np.array([*p, 1]))[:3]
        self.origin = self.to_world(CAB)
        self.rear = self.to_world((-2.6, -0.75, 2.46))
        self.step = None
        self.local = np.linalg.inv(matrix)
        self.view = view
        from hashlib import sha256
        from PIL import Image

        decal = root / "CabFire/Assets/T_cab_road.png"
        if (
            sha256(decal.read_bytes()).hexdigest()
            != "a961b4a3d4badf95970c3776837ee099f796eb4fafa04bf91e9b319574548a24"
        ):
            raise ValueError("Changed spill")
        with Image.open(decal) as image:
            self.decal = np.array(image, dtype="f") / 255

        self.report = []

    def prepare(self, step, depth):
        self.depth[STREET] = depth
        if self.step == step:
            return
        self.step = step
        self.burn = []
        # Separate apertures. A joint in the cover opens before light shows
        # inside it. At the high camera only the larger sources are visible.
        for i, (source, kind, size, angle, phase, gain) in enumerate(
            [
                (SPILL, "skirt", 0.78, -0.53, 13, 1.0),
                ((3.32, -0.84, 2.21), "crown", 0.71, -0.91, 34, 0.94),
                (CAB, "crown", 1.02, -0.34, 2, 1.0),
                ((0.15, -0.58, 1.96), "crown", 0.89, -0.71, 42, 1.0),
                ((-1.57, -0.54, 1.87), "crown", 1.03, 0.13, 23, 1.0),
                ((-2.94, -0.49, 1.86), "crown", 0.8, -0.16, 53, 0.95),
            ]
        ):
            if (
                (i == 1 and self.h == 150)
                or (i == 3 and step < 2)
                or (i == 4 and step < 7)
                or (i == 5 and step < 12)
            ):
                continue
            emitter = Rays(
                self,
                self.to_world(source),
                kind,
                size,
                angle,
                stride=1 if self.h == 40 or i in (0, 2, 4) else 3,
            )
            self.burn.append((i, emitter, kind, phase, gain))

    def flames(self, rgb, f):
        cab, road, bed = heat(f)
        levels = [
            road,
            cab,
            cab,
            bed * (1 - ease(f, 327, 381)),
            bed * ease(f, 300, 329),
            bed * ease(f, 332, 361),
        ]
        count = 0
        for i, rays, kind, phase, gain in self.burn:
            power = float(levels[i])
            if power <= 0:
                continue
            # Different playback phases and rates break the shared cycle.
            index = (round((f - 225) * (1.0 + 0.048 * (i - 1))) + phase) % LENGTH
            field = rays.field(self.gas[kind][index], power, f / FPS)
            rgba = rays.integrate(field, self.bounds[kind][index])
            y, x = rays.region
            box = (y - PAD[1], x - PAD[0])
            strength = min(1.0, power * 1.6) * gain
            rgb[box] = (
                rgb[box] * (1 - rgba[..., 3:] * strength) + rgba[..., :3] * strength
            )
            count += rays.samples
        return count

    def cloud(self, rgb, packet):
        p, k, a, d, opacity, turn, haze = packet
        x, y, z, mag = self.project(p)
        x, y = x - PAD[0], y - PAD[1]
        width = d * mag
        r = 0.66 * width
        left, right = max(0, int(x - r)), min(1280, int(x + r) + 1)
        top, end = max(0, int(y - r)), min(720, int(y + r) + 1)
        if top >= end or left >= right:
            return 0
        xs = ((np.arange(left, right, dtype="f") + 0.5 - x) / width)[None, :].astype(
            "f"
        )
        ys = ((np.arange(top, end, dtype="f") + 0.5 - y) / width)[:, None].astype("f")
        cs, sn = cos(turn), sin(turn)
        tile = light(self.field, k, a, self, turn)
        # Late wisps catch more skylight. Warm the underside above the openings.
        tile[..., :3] += tile[..., 3:] * (
            np.array([0.013, 0.015, 0.018]) * (0.42 + 0.72 * a)
            + np.array([0.115, 0.118, 0.126]) * haze
            + np.array([0.18, 0.039, 0.004]) * (1 - haze) * (1 - ease(a, 0.04, 0.25))
        )
        col = fetch(tile, 0.5 + cs * xs + sn * ys, 0.5 + cs * ys - sn * xs)
        region = np.s_[top:end, left:right]
        coverage = fog(self.depth[STREET][region], z, 0.89)
        col *= (opacity * coverage)[..., None]
        rgb[region] *= 1 - col[..., 3:]
        rgb[region] += col[..., :3]
        return int(np.count_nonzero(col[..., 3] > 0.015))

    def cast(self, rgb, packets):
        # Soft obscuration on the reconstructed receivers. The sky contribution
        # remains. Do this before adding the light emitted by the flames.
        sun = self.sun
        side = np.cross([0, 0, 1], sun)
        side /= np.linalg.norm(side)
        axes = np.array([side, np.cross(sun, side), sun]).T
        scale = 1 if self.h == 40 else 0.31
        x, y, _, _ = self.project(self.origin)
        x, y = int(x - PAD[0]), int(y - PAD[1])
        left, right = max(0, x - int(130 * scale)), min(1280, x + int(840 * scale))
        t, b = max(0, y - int(215 * scale)), min(720, y + int(320 * scale))
        box = np.s_[t:b, left:right]
        z = self.depth[STREET][box]
        rays = (
            -self.back
            + (
                (np.arange(left, right)[None, :, None] + 0.5 - 640) * self.right
                + (360 - np.arange(t, b)[:, None, None] - 0.5) * self.up
            )
            / self.focal
        )
        pos = ((self.eye - self.origin + rays * z[..., None]) @ axes).astype("f")
        optical = np.zeros(z.shape, "f")
        for p, _, _, diameter, opacity, _, _ in packets:
            c = (p - self.origin) @ axes
            radius = 0.45 * diameter
            valid = abs(pos[..., 1] - c[1]) < radius
            optical[valid] += opacity * shadow(*pos[valid].T, c, radius)
        rgb[box] *= (1 - 0.43 * (-np.expm1(-optical)))[..., None]

    def stain(self, rgb, f):
        x, y, _, scale = self.project(self.to_world(SPILL))
        i, j = round(x - PAD[0]), round(y - PAD[1])
        r = round(scale * 3.2)
        box = np.s_[j - r : j + r, i - r : i + r]
        pos = self.eye + self.view.rays[box] * self.depth[STREET][box][..., None]
        local = pos @ self.local[:3, :3].T + self.local[:3, 3]
        u, v, z = np.moveaxis(local, -1, 0)
        sample = fetch(
            self.decal, 0.5 + (u - SPILL[0]) / 3.5, 0.5 - (v - SPILL[1]) / 3.5
        )
        char = np.maximum(sample[..., 1], 0.71 * sample[..., 0])
        char *= ease(f, 244, 351) * (1 - ease(z, 0.105, 0.18))
        rgb[box] *= 1 - 0.79 * char[..., None]

    def draw(self, rgb, f, active=True):
        self.stain(rgb, f)
        trail = list(puffs(f, self.origin, self.rear))
        if trail:
            self.cast(rgb, trail)
        samples = self.flames(rgb, f) if active else 0
        # Only the large detached curls need a depth order against one another.
        area = sum(
            self.cloud(rgb, p) for p in sorted(trail, key=lambda p: p[0] @ self.back)
        )
        self.report.append((f, samples, area))
