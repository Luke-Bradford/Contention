"""Own-made tiling roof weathering for the run-20 buildings (#692). Plain Python + numpy, no `unreal`, so test_building_weather.py runs
anywhere; setup_buildings_r20.py imports the two PNGs this writes and the master material samples them.

Why: the run's ageing mask is one 2K texture per building on UV1, and a whole roof is one island of it, so a roof's stains and growth
are smooth blotches that read as blur at 40 m and 150 m, with the tile courses lost under them. These two textures replace the mask on
the roof sets (ClayTile, ProfileSheet), at a texel density a roof can carry:
  weather   tiles every WEATHER_REPEAT_M metres in world XY (1024 px, about 0.8 cm a texel). R = calm broad staining (dirt),
            G = sparse moss and lichen patches, B = fine grain (about 8 cm) that breaks flat colour.
  tile_tone aligned with ClayTile's UV0 (1024 px = 8 rows of 8 tiles, odd rows offset by half a tile): R = one tone per tile, so
            single tiles read as courses at 40 m and as speckle at 150 m.
Everything is seeded, periodic (it tiles with no seam) and made from noise only: nothing here is traced from or named after a source.
"""
import numpy as np

import building_r20

SIZE = 1024
WEATHER_REPEAT_M = building_r20.WEATHER_REPEAT_M
TILE_ROWS = 8      # ClayTile_BC: 8 rows, 128 px high; every tile 128 px wide, odd rows offset by 64 px
TILE_PX = SIZE // TILE_ROWS
SEED = 692


def _periodic_noise(rng, cells, size=SIZE):
    """Smooth periodic value noise with `cells` lattice cells across the image, values 0..1."""
    lattice = rng.random((cells, cells))
    t = np.linspace(0.0, cells, size, endpoint=False)
    i0 = np.floor(t).astype(int) % cells
    i1 = (i0 + 1) % cells
    f = t - np.floor(t)
    f = f * f * (3.0 - 2.0 * f)
    top = lattice[i0][:, i0] * (1 - f)[None, :] + lattice[i0][:, i1] * f[None, :]
    bot = lattice[i1][:, i0] * (1 - f)[None, :] + lattice[i1][:, i1] * f[None, :]
    return top * (1 - f)[:, None] + bot * f[:, None]


def _fbm(rng, base_cells, octaves, gain=0.5):
    total = np.zeros((SIZE, SIZE))
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        total += amp * _periodic_noise(rng, base_cells * 2 ** o)
        norm += amp
        amp *= gain
    return total / norm


def weather():
    """(SIZE, SIZE, 3) uint8: R broad staining, G moss patches, B fine grain."""
    rng = np.random.default_rng(SEED)
    broad = _fbm(rng, 6, 3)                         # features from about 1.3 m down to 30 cm
    broad = np.clip((broad - 0.5) * 2.2 + 0.5, 0.0, 1.0)
    moss = _fbm(rng, 4, 4)
    moss = np.clip((moss - 0.58) * 5.0, 0.0, 1.0)   # sparse patches only
    grain = _periodic_noise(rng, 128) * 0.6 + _periodic_noise(rng, 256) * 0.4
    out = np.stack([broad, moss, grain], axis=-1)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


def tile_tone():
    """(SIZE, SIZE) uint8: one tone per clay tile, matching ClayTile's UV0 grid (tiles 128 x 128 px, odd rows shifted 64 px)."""
    rng = np.random.default_rng(SEED + 1)
    out = np.zeros((SIZE, SIZE))
    for row in range(TILE_ROWS):
        shift = TILE_PX // 2 if row % 2 else 0
        tones = rng.random(SIZE // TILE_PX)
        for col, tone in enumerate(tones):
            x0 = col * TILE_PX
            xs = (np.arange(x0, x0 + TILE_PX) + shift) % SIZE
            # a little gradient down each tile: the lower end of a pan tile sits in shadow and holds dirt
            grad = np.linspace(0.0, 0.18, TILE_PX)[:, None]
            out[row * TILE_PX:(row + 1) * TILE_PX, xs] = np.clip(tone * 0.82 + grad, 0.0, 1.0)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


def write(folder):
    from PIL import Image
    import os
    os.makedirs(folder, exist_ok=True)
    Image.fromarray(weather()).save(os.path.join(folder, "B_Weather.png"))
    Image.fromarray(np.repeat(tile_tone()[..., None], 3, axis=-1)).save(os.path.join(folder, "B_TileTone.png"))
    return [os.path.join(folder, "B_Weather.png"), os.path.join(folder, "B_TileTone.png")]


if __name__ == "__main__":
    import sys
    for p in write(sys.argv[1] if len(sys.argv) > 1 else "D:/Contention/work/692/tex"):
        print(p)
