"""Make a private UE fixture from the full-weight parts of Vale's #933 terrain."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from muzzle import profile
from muzzle_check import read
from vale_landform import sample

VALE = '28769d3b2b67d145ff18fae528a91bec6b13dd5063d13873fe12dc6d27e06caa'
# Muzzle XY in map metres. The bearing is east, so local +Y is south.
PATCHES = [(390, 380), (700, 691), (392, 491), (319, 212), (244, 423), (617, 587)]


def check(grade, out):
    grid = np.frombuffer(read(grade, VALE), '<f4').reshape(2049, 2049, 2)
    pixels = np.zeros((256, 256), 'u1')
    rows = []
    for slot, (x, y) in zip((0, 1, 7, 8, 21, 63), PATCHES, strict=True):
        base = sample(grid, x, y)[0]

        def patch(n):
            u = np.linspace(-12., 12., n)
            v = sample(grid, x+3.+u[None, :], y-u[:, None])
            if v[:, :, 1].min() < .9999:
                raise ValueError('Need a full-weight section')
            return v[:, :, 0]-base

        truth = patch(49)
        header, tile = profile(patch(32).ravel(), slot)
        low, high, _ = header
        a = np.frombuffer(tile, 'u1').reshape(32, 32)
        i, j = divmod(slot, 8)
        pixels[32*i:32*(i+1), 32*j:32*(j+1)] = a
        # Compare bilinear reconstruction against the independent half-metre grid.
        axis = np.linspace(-12., 12., 49)
        core = np.hypot(axis[None, :]+2., axis[:, None]) < 8.75
        cases = []
        for source in (patch(3), low+a.astype(float)*(high-low)/255.):
            src = np.linspace(-12., 12., len(source))
            horizontal = np.array([np.interp(axis, src, row) for row in source])
            fit = np.array([np.interp(axis, src, row) for row in horizontal.T]).T
            cases.append(np.percentile(np.abs(fit-truth)[core], (50, 95, 100)))
        print((x, y), 'coarse and profile errors (m) p50 p95 max', np.round(cases, 4).tolist())
        # Require worst-case error below one voxel (18.75 cm).
        if cases[1][2] >= .1875:
            raise ValueError('Lost ground contact')
        rows.append(dict(x=x, y=y, header=header, height=truth.ravel().tolist()))
    out.mkdir(exist_ok=False)
    Image.fromarray(pixels).save(out/'T_TestGrade.png')
    (out/'patches.json').write_text(json.dumps(rows), encoding='utf8')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
