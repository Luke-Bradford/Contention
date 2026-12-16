"""Stage the same wreck with a dry apron or an authored surface spill."""

import sys
from pathlib import Path
import numpy as np
from PIL import Image

from deck_check import sheet, srgb, verify as check_kit
from deck_fire import checked, WIDTH, HEIGHT, HEIGHTS
from deck_draw import Court, UP, shade, fetch, mip, curve, knots, smoke_origin
from runoff import N, STEP, ORIGIN, CONTACT, SMOULDER, FLOW_TIME, verify, grade, ramp

SECONDS = 10
COUNT = 256
FPS = COUNT / SECONDS
LEAD = 0.48
VARIANTS = ("dry", "spill")
# Surface accent points only. Never derive an event from the decal.
ACCENTS = [
    (502.74, 583.37, 1.68, 1.14),
    (502.94, 582.94, 1.39, 1.51),
    (503.14, 583.62, 1.18, 1.62),
    (503.35, 583.27, 1.31, 1.79),
    (503.24, 582.65, 0.98, 2.12),
]


def cell(x, y):
    i = int(np.floor((x - ORIGIN[0]) / STEP))
    j = int(np.floor((ORIGIN[1] - y) / STEP))
    if not (0 <= i < N and 0 <= j < N):
        raise ValueError("Outside apron")
    return j, i


def levels(t, wet):
    # A ten-second time lapse. The sim supplies the real transition times.
    active = 1 - ramp(3.75, 6.46, t)
    floor = (ramp(1.14, 1.77, t) * (1 - ramp(3.46, 5.94, t))) if wet else 0.0
    smoke = 1 - ramp(3.7, 6.72, t)
    grey = ramp(4.57, 6.24, t) * (1 - ramp(7.46, 9.48, t))
    return active, floor, smoke, grey


def clock(t):
    return ramp(LEAD, LEAD + FLOW_TIME, t)


def contact(c, x, y, screen_depth):
    # Depth is camera-forward Z. Recover the shaded point in stage metres.
    return c.eye + screen_depth[..., None] * (
        -c.back
        + (x[..., None] + 0.5 - WIDTH * 0.5) * c.right / c.focal
        - (y[..., None] + 0.5 - HEIGHT * 0.5) * c.up / c.focal
    )


def sample(surface, z, road, points):
    u = (points[..., 0] - ORIGIN[0]) / (N * STEP)
    v = (ORIGIN[1] - points[..., 1]) / (N * STEP)
    inside = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    i, j = (
        np.clip((u * N).astype(int), 0, N - 1),
        np.clip((v * N).astype(int), 0, N - 1),
    )
    valid = inside & road[j, i] & (abs(points[..., 2] - z[j, i]) < 0.034)
    # Filter premultiplied channel values. An empty neighbour must not
    # advance the front to time zero at a soft edge.
    data = surface.copy()
    data[..., :3] *= data[..., 3:]
    result = fetch(data, u, v)
    result[..., :3] /= np.maximum(result[..., 3:], 1e-6)
    result[..., 3] *= valid
    return result


def ember_paths(z, road):
    # Brief falling flecks and a spray of smaller glints after each contact.
    rng = np.random.default_rng(6216)
    for i in range(19):
        born = 1.0 + i * 0.137
        start = np.array([502.635, 583.315, 12.53]) + rng.uniform(-0.105, 0.105, 3)
        end = np.array([502.86, 583.29, 0.0]) + rng.uniform(
            [-0.11, -0.37, 0], [0.44, 0.3, 0]
        )
        j, k = cell(*end[:2])
        if not road[j, k]:
            raise ValueError("Unverified landing")
        end[2] = z[j, k] + 0.016
        life = np.sqrt(2 * (start[2] - end[2]) / 9.81)
        velocity = (end - start) / life + UP * 4.905 * life
        yield born, start, velocity, life
        for _ in range(3):
            velocity = rng.uniform([-1.3, -1.5, 0.75], [1.42, 1.46, 1.88])
            yield born + life, end, velocity, 2 * velocity[2] / 9.81


def energy(fire):
    a = fire[..., 3].mean(axis=(1, 2))
    return (a + 0.53 * np.roll(a, 32)) / (1.53 * a.mean())


def shade_surface(fire):
    # Thinner and less luminous near the road. Keep the premultiplied
    # radiance and alpha together when masking the tips.
    x = np.linspace(-1, 1, fire.shape[1])[None, None, :]
    phase = np.arange(64)[:, None, None] * np.pi / 32
    m = 0.52 + 0.42 * np.sin(phase * 3 + 11 * x)
    return fire * m[..., None].astype("f")


class Apron(Court):
    def __init__(self, root, h):
        if h not in HEIGHTS:
            raise ValueError("Height")
        super().__init__(root, f"day{h}")
        base = root / f"day{h}"
        self.exposure = np.array([2.08, 2.21, 2.37], dtype="f")
        self.base = curve(self.cold * self.exposure)
        self.height_map, self.road = grade(root)
        surface = verify(root)
        art = root.parent / "WreckFire"
        check_kit(art / "Kit")
        self.fire, self.plume, self.trail = shade("new", self, art)
        path = root.parent.parent / "Combat/Kills/Textures/smoulder_loop.png"
        checked(path, SMOULDER)
        smoke = sheet(path).astype("f") / 255
        smoke[..., :3] = srgb(smoke[..., :3]) * 0.39
        self.mist = mip(smoke, 128 if h == 40 else 64)
        self.arcs = list(ember_paths(self.height_map, self.road))
        self.points = []
        for x, y, size, start in ACCENTS:
            j, i = cell(x, y)
            if surface[j, i, 3] < 0.5 or clock(start) < surface[j, i, 0] + 0.017:
                raise ValueError(
                    f"Accent ahead of wet front {x:.2f} {y:.2f} {surface[j, i]} {clock(start)}"
                )
            self.points.append(
                (np.array([x, y, self.height_map[j, i] + 0.032]), size, start)
            )
        r = self.radius
        cx, cy = WIDTH // 2, HEIGHT // 2
        self.area = np.s_[cy - r : cy + r, cx - r : cx + r]
        y, x = np.mgrid[self.area]
        world = contact(self, x, y, self.depth[self.area])

        def plate(file):
            a = np.load(base / file, allow_pickle=False)
            if a.shape != self.cold.shape or not np.isfinite(a).all():
                raise ValueError(file)
            return a[self.area].copy()

        self.response = sample(surface, self.height_map, self.road, world)
        # A second ray-to-Z conversion once erased most of the decal.
        # This is a fixed comparison, so guard its projected footprint too.
        expected = {40: 3105, 150: 335}[h]
        if not np.isclose(self.response[..., 3].sum(), expected, rtol=0.08):
            raise ValueError("Check road projection and camera depth")
        self.wet = plate("wet/coldImage.npy")
        self.warm = plate("wet/litImage.npy") - self.wet
        self.range = np.linalg.norm(world[..., :2] - CONTACT, axis=-1).astype("f")
        self.gloss = (
            np.maximum(0, plate("glints.npy") - self.wet)
            * (1 - ramp(2.45, 4.67, self.range))[..., None]
        )
        self.on_road = abs(world[..., 2] - 11.94) < 0.09
        # Reflect the viewing ray from a rough world-space surface. The
        # same active flame samples light both the viewer and the apron.
        self.surface = self.response[..., 3] > 0.0
        self.xy = world[self.surface]
        xx, yy = self.xy[:, :2].T
        n = np.column_stack(
            [
                0.015 + 0.025 * np.sin(85 * xx + yy) * np.sin(52 * yy),
                -0.003 + 0.046 * np.cos(91 * yy + 7 * xx) * np.sin(44 * xx),
                np.ones_like(yy),
            ]
        )
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        incoming = self.xy - self.eye
        incoming /= np.linalg.norm(incoming, axis=1, keepdims=True)
        self.reflected = incoming - 2 * n * (incoming * n).sum(axis=1, keepdims=True)
        self.flare = shade_surface(self.fire)
        n = self.fire.shape[1]
        # Interrupt the double peaks at different heights. Keep bright roots.
        y, x = np.mgrid[0:n, 0:n].astype("f") / n
        phi = np.arange(64, dtype="f")[:, None, None] * np.pi / 32
        g = (
            0.83
            + 0.19 * np.sin(phi * 3 + 14 * x - 5 * y)
            + 0.12 * np.cos(phi * 7 - 9 * y + 4 * x)
        )
        # Let one tongue collapse while another peels away in the wind.
        lift = ramp(-0.11, 0.12, x - 0.5) * 2 - 1
        tip = ramp(
            0.14,
            0.62,
            y + 0.245 * lift * np.cos(phi * 2) + 0.11 * np.sin(phi * 3 + 17 * x - 0.76),
        )
        self.fire *= np.minimum(1.0, g * (0.065 + 0.935 * tip))[..., None]
        self.energy = energy(self.fire)

    def reflect(self, point, tile, size, amount):
        axis = np.cross(self.right, UP)
        offset = self.xy - point
        distance = -(offset @ axis) / (self.reflected @ axis)
        local = offset + distance[:, None] * self.reflected
        u = 0.5 + local @ self.right / size
        v = 246 / 256 - local[:, 2] / size
        value = fetch(tile, u, v)[:, :3]
        value *= (
            (distance > 0) * (0.061 + (1 - ramp(0.15, 1.8, distance)) * 0.12) * amount
        )[:, None]
        return value

    def road_pass(self, t, warm, floor):
        patch = self.rgb[self.area]
        arrival, residue, burn, a = self.response.transpose(2, 0, 1)
        front = ramp(-0.017, 0.017, clock(t) - arrival) * ramp(LEAD, LEAD + 0.28, t)
        patch_alpha = a * front
        age = ramp(2.0, 6.94, t) * burn * (1 - ramp(1.0, 2.25, self.range))
        stain = self.wet + warm * self.warm + [0.0031, 0.0036, 0.0042]
        # Leave a matte burnt edge by the hull and retain specular wetness
        # farther down the gutter after the direct light has gone.
        sheen = (0.47 + 0.53 * residue) * (1 - 0.57 * age)
        pigment = patch * (0.31 - 0.125 * age)[..., None]
        changed = pigment + (stain - pigment) * sheen[..., None]
        patch += (changed - patch) * patch_alpha[..., None]
        light = self.gloss / (1 + 45 * self.gloss[..., 0:1])
        # Restrict bright specular returns to the part already wet. The
        # diffuse response on dry stones and steel stays visible.
        patch += (
            np.where(
                self.on_road[..., None],
                light * (0.13 + 0.87 * patch_alpha[..., None]),
                self.gloss,
            )
            * floor
            * 0.78
        )
        if floor:
            reflected = self.reflection()
            bounce = np.zeros_like(patch)
            bounce[self.surface] = reflected
            soft = 0.48 * bounce + 0.13 * sum(
                np.roll(bounce, k, axis=axis) for axis in (0, 1) for k in (-1, 1)
            )
            patch += soft * patch_alpha[..., None] * 0.62

    def flecks(self, t):
        for born, p, v, life in self.arcs:
            age = t - born
            if not 0 < age < life:
                continue
            point = p + age * v - 4.905 * age * age * UP
            x, y, z, _ = self.project(point)
            ix, iy = int(x), int(y)
            if not 3 <= ix < WIDTH - 3 or not 3 <= iy < HEIGHT - 3:
                continue
            box = np.s_[iy - 3 : iy + 4, ix - 3 : ix + 4]
            j, i = np.mgrid[box]
            glint = np.exp(-((j + 0.5 - y) ** 2 * 0.74 + (i + 0.5 - x) ** 2 * 1.34))
            glint *= (
                np.clip((self.depth[box] - z) / 0.07, 0, 1)
                * np.sin(np.pi * age / life) ** 0.59
            )
            self.rgb[box] += glint[..., None] * [1.64, 0.32, 0.02]

    def light_cues(self, t, a, active, floor):
        pulse = self.energy[a]
        floor *= self.energy[(a + 19) % 64] ** 2
        warm = active * 1.12 * pulse**1.68
        return warm, floor

    def ignite(self, t, a, floor):
        self.fronts = []
        if floor:
            for j, (p, size, start) in enumerate(self.points):
                intensity = floor * ramp(start, start + 0.45, t)
                if intensity <= 0:
                    continue
                tile = self.flare[(a + 7 * j + 13) % 64, :, :: (1 if j % 2 else -1)]
                self.fronts.append(
                    (
                        p,
                        tile,
                        size * (0.61 + 0.43 * intensity),
                        min(1.0, intensity * 0.91),
                    )
                )

    def reflection(self):
        reflected = np.zeros_like(self.xy)
        for p, tile, size, amount in self.fronts:
            reflected += self.reflect(p, tile, size, amount)
        return reflected

    def crown(self, t, a, active):
        for j, (p, width) in enumerate(zip(self.sources, [3.92, 1.96], strict=True)):
            tile = self.fire[(a + j * 32) % 64, :, :: (1 - 2 * j)]
            self.layer(
                p - 0.115 * UP,
                tile,
                width * (0.53 + 0.47 * active),
                min(1.0, active * 1.44),
                turn=self.angle * (0.27 + 0.21 * j),
            )

    def skirt(self):
        for p, tile, size, amount in self.fronts:
            self.layer(p, tile, size, amount, turn=self.angle * 0.58, soft=0.08)

    def base_pass(self, t, wet):
        self.rgb = self.cold.copy()

    def trail_pass(self, source, t, wet):
        for point, k, size, opacity, turn in knots(
            source, self.right, t, True, end=SECONDS
        ):
            age = (point[2] - source[2]) / 6 - 0.58
            # Previously emitted smoke continues moving after the fire ends.
            life = levels(t - age, wet)[2] * (1 - ramp(7.48, 9.48, t))
            if life > 0:
                self.layer(point, self.trail[k], size, opacity * life, 0.5, turn, 0.4)

    def draw(self, index, variant):
        if index not in range(COUNT) or variant not in VARIANTS:
            raise ValueError("Bad take")
        wet = variant == "spill"
        t = index / FPS
        active, floor, smoke, grey = levels(t, wet)
        a = index % 64
        warm, floor = self.light_cues(t, a, active, floor)
        x, y = WIDTH // 2, HEIGHT // 2
        r = self.radius
        self.bounds = [(x - r, x + r, y - r, y + r)]
        self.base_pass(t, wet)
        self.foot = np.zeros(2)
        self.rgb[self.area] += self.lit[self.area] * warm
        self.ignite(t, a, floor)
        if wet and t >= LEAD:
            self.road_pass(t, warm, floor)
        source = smoke_origin(self.sources.mean(axis=0), self.smoke, True)
        self.trail_pass(source, t, wet)
        if smoke:
            self.layer(
                source,
                self.plume[(index // 2) % 64],
                12,
                0.89 * smoke,
                turn=self.angle,
                soft=0.4,
            )
        if grey:
            self.layer(
                source,
                self.mist[int(t * 64 / 6.5) % 64],
                8.6,
                grey,
                turn=self.angle * 0.76,
                soft=0.23,
            )
        if active:
            self.crown(t, a, active)
            if self.h == 40:
                self.embers(t)
        if floor:
            self.layer(
                self.points[0][0],
                self.mist[int(22 + t * 64 / 6.5) % 64],
                3.8,
                min(1.0, 0.62 * floor),
                turn=self.angle * 0.82,
                soft=0.14,
            )
            self.skirt()
        if wet and self.h == 40:
            self.flecks(t)
        left, right, top, bottom = zip(*self.bounds)
        roi = np.s_[min(top) : max(bottom), min(left) : max(right)]
        frame = self.base.copy()
        frame[roi] = curve(self.rgb[roi] * self.exposure)
        return frame


if __name__ == "__main__":
    folder, h, *frames = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    c = Apron(root, int(h))
    print("Projected wet pixels", c.response[..., 3].sum())
    for n in map(int, frames):
        for variant in VARIANTS:
            frame = c.draw(n, variant)
            Image.fromarray(frame).save(root / f"{variant}{h}-{n}.png")
