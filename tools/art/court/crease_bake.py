"""Bake a buckled sheet's normal slopes, chipped paint and dirt. Run outside UE."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from crease import PIN, SIZE, bindings, records, width
from mg_output import release


def ramp(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def field(pattern, span):
    """X runs towards the hinge. Y runs up. All distances in cm."""
    w, h = SIZE
    dx, dy = span/w, 52./h
    seed = int.from_bytes(sha256(pattern.encode('ascii')).digest()[:8], 'little')
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:h, :w]
    x, y = (x+.5)*dx, (y+.5)*dy

    def noise(sx, sy):
        grid = rng.uniform(-1., 1., (int(52/sy)+2, int(span/sx)+2))
        a, b = (x/sx).astype(int), (y/sy).astype(int)
        r, s = ramp(x/sx-a), ramp(y/sy-b)
        return ((1.-s)*((1.-r)*grid[b, a]+r*grid[b, a+1])
                + s*((1.-r)*grid[b+1, a]+r*grid[b+1, a+1]))

    coarse = noise(22, 13)
    medium = noise(8, 3.2)
    flake = noise(2.7, 1.4)
    tooth = noise(1., .68)
    grit = flake*.41+tooth*.32+medium*.27
    edge = np.minimum(np.minimum(x, span-x), np.minimum(y, 52.-y))

    # D sits proud of ABC. The shared AC edge is a trough. Vary the
    # pressure along it and let the folds die away at the rolled rim.
    d = y-52.*x/span+1.9*noise(21., 24.)+.55*medium
    strength = ramp(.87+.34*coarse+.16*medium)*ramp(edge/4.)
    root = np.exp(-np.square(d/3.5))
    lip = np.exp(-np.square((np.abs(d)-5.3)/3.3))
    buckle = np.exp(-np.square((d-12.+.115*x)/3.8))*ramp(.9-x/span)
    z = strength*(.51*lip-1.26*root-.50*buckle+.12*medium+.043*grit)
    dv, du = np.gradient(-z, dy, dx)

    # Short fractures expose the shoulders. The return at the latch
    # catches abrasion as it pulls away from the frame.
    rim = ramp((2.5+2.*grit-edge)/1.8)*ramp(.94-x/span)
    shoulder = np.exp(-np.square((np.abs(d)-4.8+1.8*grit)/2.5))
    steel = ramp(2.4*(strength*shoulder+.77*rim+.71*grit+.21*coarse-.59))
    dirt = ramp(.78*rim+strength*(.98*root+.28*lip+.44*buckle+.14*coarse+.16*grit))
    return np.stack((.5+.5*du, .5+.5*dv, steel, dirt), axis=-1)


def bake(plates, out):
    panels = records(plates.read_bytes())
    with release(out) as dest:
        files = {}
        for mesh, parent, pattern in bindings():
            if parent == 'char':
                continue
            a = field(pattern, width(panels[mesh]))
            if not np.isfinite(a).all():
                raise ValueError(pattern)
            tex = dest/('T_Fold_'+pattern+'.png')
            Image.fromarray(np.rint(255*np.clip(a, 0., 1.)).astype('u1')).save(tex)
            files[tex.name] = sha256(tex.read_bytes()).hexdigest()
        doc = {'plates': PIN, 'files': files}
        (dest/'crease.json').write_bytes((json.dumps(doc, indent=2)+'\n').encode())


if __name__ == '__main__':
    src, dst = sys.argv[1:]
    bake(Path(src), Path(dst))
