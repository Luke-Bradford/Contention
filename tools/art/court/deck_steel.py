"""One wrap-safe linear surface map for the existing metre UVs."""

from pathlib import Path
import sys
import numpy as np

from combat_atlas import png, smooth

SIZE = 512


def mask():
    # Every octave is periodic. Use one 2.8 m square at both detail levels.
    y, x = np.indices((SIZE, SIZE), dtype=float)
    rng = np.random.default_rng(9016)

    def layer(n, skew=0):
        tex = rng.normal(size=(n, n))
        u, v = (x + skew * y) * n / SIZE, y * n / SIZE
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = smooth(0, 1, u - i), smooth(0, 1, v - j)
        return (1 - b) * (
            (1 - a) * tex[j % n, i % n] + a * tex[j % n, (i + 1) % n]
        ) + b * ((1 - a) * tex[(j + 1) % n, i % n] + a * tex[(j + 1) % n, (i + 1) % n])

    broad = 0.73 * layer(4) + 0.42 * layer(8) + 0.24 * layer(19)
    plate = broad + 0.29 * layer(31) + 0.18 * layer(76)
    grain = 0.6 * layer(91, 1) + 0.5 * layer(213) + 0.32 * layer(441)
    edge = 1 - smooth(0.02, 0.16, abs(plate - 0.2 + 0.12 * grain))
    ash = smooth(0.12, 0.58, plate + 0.22 * grain)
    rough = 0.69 + 0.14 * ash + 0.08 * grain + 0.07 * edge
    value = 0.35 + 0.13 * plate + 0.29 * ash + 0.21 * edge + 0.076 * grain
    pits = 0.53 + 0.21 * ash + 0.16 * grain - 0.3 * edge
    rgb = np.stack((value, rough, pits, np.ones_like(ash)), 2)
    return np.rint(np.clip(rgb, 0, 1) * 255).astype("uint8")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.exists():
        raise FileExistsError(target)
    png(target, mask())
