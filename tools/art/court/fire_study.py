"""Revisit the same fixed burnout shots with moving volumes instead of cards."""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

from deck_draw import UP
from fire_ranges import limits
from fire_volume import load, LENGTH
from fire_rays import Rays, CROSS
from runoff import verify, STEP, ORIGIN
from runoff_stage import Apron, VARIANTS
from runoff_film import encode


def pulses(data):
    # Weight the bright parts, suppress single-frame jolts, preserve the loop.
    e = np.maximum(0.0, data.astype("f") / 255 - 0.31) ** 2
    p = e.sum(axis=(1, 2, 3))
    return np.clip(
        (0.6 * p + 0.2 * np.roll(p, 1) + 0.2 * np.roll(p, -1)) / p.mean(), 0.42, 1.62
    )


def receiver(surface):
    def mask(xy):
        i = np.floor((xy[..., 0] - ORIGIN[0]) / STEP).astype("i")
        j = np.floor((ORIGIN[1] - xy[..., 1]) / STEP).astype("i")
        if (
            i.min() < 0
            or j.min() < 0
            or i.max() >= surface.shape[1]
            or j.max() >= surface.shape[0]
        ):
            raise ValueError("Spill outside surveyed apron")
        return surface[j, i, 0], surface[j, i, 3]

    return mask


class Volume(Apron):
    def __init__(self, root, h):
        base = root.parent / "Runoff"
        super().__init__(base, h)
        self.data = load(root)
        self.limits = limits(root, self.data)
        self.energy = 0.68 * pulses(self.data["crown"]) + 0.32
        self.lower = 0.63 * pulses(self.data["skirt"]) + 0.37
        road = receiver(verify(base))
        self.high = Rays(self, self.sources[0] - 0.22 * UP, "crown", 1.22, CROSS)
        self.low = Rays(self, self.sources[1] - 0.16 * UP, "crown", 0.65, CROSS + 0.54)
        place = np.array([503.01, 583.12, 11.945])
        self.run = Rays(self, place, "skirt", 1.07, 1.18, road)
        self.mirror = Rays(self, place, "skirt", 1.07, 1.18, road, True)

    def light_cues(self, t, a, active, floor):
        self.intensity = floor
        return active * 0.83 * self.energy[a] ** 1.33, floor * self.lower[a] ** 1.2

    def ignite(self, t, a, floor):
        if floor:
            self.flow = self.run.field(self.data["skirt"][a], self.intensity, t)
            self.lower_bounds = self.limits["skirt"][a]
            self.burn = min(1.0, self.intensity * 1.57)

    def reflection(self):
        # Trace back from the same rough reflection rays as the previous study.
        return self.mirror.integrate(self.flow, self.lower_bounds)[:, :3] * (
            0.23 * self.burn
        )

    def crown(self, t, a, active):
        for emitter, phase in ((self.high, a), (self.low, (a + 29) % LENGTH)):
            gas = emitter.field(self.data["crown"][phase], active, t)
            emitter.blend(
                self.rgb, gas, min(1.0, active * 1.39), self.limits["crown"][phase]
            )

    def skirt(self):
        self.run.blend(self.rgb, self.flow, self.burn, self.lower_bounds)


if __name__ == "__main__":
    mode, folder, height, *args = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    h = int(height)
    if mode == "encode":
        take, ff = args
        encode(root, h, take, ff, scene=Volume)
    elif mode == "frames":
        c = Volume(root, h)
        for n in map(int, args):
            print(h, n, flush=True)
            frame = c.draw(n, VARIANTS[1])
            Image.fromarray(frame).save(root / f"pilot{h}-{n}.png")
    else:
        raise ValueError(mode)
