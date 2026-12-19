"""Measure the fixed 1080p Coal camera at +4.333 s. Run outside Unreal."""

from math import cos, radians, sin, tan
from pathlib import Path
import sys

import numpy as np
from PIL import Image


def masks(height):
    """Project sample discs through the fire socket and down the wind axis."""
    a = radians({40: 42.17779, 150: 52.78174}[height])
    eye_y = (height-2.35)/tan(a)
    v, u = np.ogrid[:1080, :1920]

    def disc(z, radius):
        x = -.33644159 + z*1.5/5.2
        y = .09647269 + z*.3/5.2
        depth = cos(a)*(eye_y-y)+sin(a)*(height-z-1.33)
        px = 960/tan(radians(25))/depth
        cx = 960+(x+1.4)*px
        cy = 540-(sin(a)*(eye_y-y)-cos(a)*(height-z-1.33))*px
        return (u-cx)**2+(v-cy)**2 < (px*radius)**2

    hot = np.logical_or.reduce([disc(i, 1.) for i in (0., .6, 1.1, 1.6)])
    upper = np.logical_or.reduce([disc(i, 1.3) for i in range(5, 11)])
    return hot, upper & ~hot


def measure(rgb, fire, smoke):
    if rgb.shape != (1080, 1920, 3):
        raise ValueError("Expected the full 1920 x 1080 camera")
    warm = rgb[fire].astype(float)
    edge = warm[:, 0]-warm[:, 2]
    peak = np.median(warm[edge >= np.quantile(edge, .9)], axis=0)
    return np.median(rgb[smoke], axis=0), peak, int((edge > 70).sum())


def report(root):
    for h in (40, 150):
        regions = masks(h)
        for name in ("day_prior", "day_slot", "day_fixed", "low_prior", "low_fixed", "bench_prior", "bench_fixed"):
            with Image.open(root/str(h)/name/"f0160.png") as frame:
                soot, flame, count = measure(np.asarray(frame.convert("RGB")), *regions)
            print(h, name, "plume", soot, "warmest decile", flame, "warm pixels", count)


if __name__ == "__main__":
    report(Path(sys.argv[1]))
