"""Project the cab-only part of the 3D bake for a depth-tested interior layer."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cab_effects import to_local
from cab_fire import CENTRE, FPS, FRAMES, SIZE, STEP
from combat_atlas import N, X, Y, bilinear, optical_depth, png, smooth, turbulence

PIVOT = (2.83, -.84, 1.6)
SPAN = 3.66
COUNT = 64
CROSS = 20
FIRST = FRAMES-COUNT+1
# In solver coordinates. Exclude all low cells belonging to the road fire.
LO = (48, 30, 20)
SHAPE = (56, 50, 50)


def read(path, k):
    import openvdb

    def field(name):
        g = openvdb.read(str(path/f'fluid_data_{k:04}.vdb'), name)
        if not np.allclose(g.transform.voxelSize(), STEP):
            raise ValueError('Unexpected voxel size')
        a = np.zeros(SHAPE, dtype=np.float32)
        g.copyToArray(a, ijk=LO)
        if not np.isfinite(a).all() or a.min() < 0.:
            raise ValueError(f'Bad {name} grid {k}')
        return a

    flame, smoke = field('flame'), field('density')
    if not flame.any():
        raise ValueError(f'No flame at {k}')
    return flame, smoke


def project(flame, smoke, k):
    # Looking into the open side, passing through the nearer smoke first.
    tau = optical_depth(smoke*STEP*2.2, 1)
    column = (flame**2.25*np.exp(-tau)).sum(axis=1).T
    origin = np.array(CENTRE)-np.array(SIZE)*.5+(np.array(LO)+.5)*STEP
    dx, dz, grain = turbulence((k-FIRST+CROSS)/COUNT, 916)
    x = (X+.5-N*.5)*(SPAN/N)
    z = (246.-Y-.5)*(SPAN/N)
    u = (x+PIVOT[0]-origin[0])/STEP + dx*.67
    v = (z+PIVOT[2]-origin[2])/STEP + dz*.91
    hot = bilinear(column, u, v)*np.clip(.76+grain*.67, .08, 1.8)
    alpha = -np.expm1(-hot*.85)*smooth(.006, .23, z)*(1-smooth(1.09, 1.59, abs(x)))
    margin = np.minimum.reduce((X, Y, N-1-X, N-1-Y))
    alpha *= smooth(6, 15, margin)
    orange = smooth(.035, 2.5, hot)
    white = smooth(1.72, 6.85, hot)
    rgb = np.stack((.24+.76*smooth(.01, .75, hot),
                    .007+.22*orange+.45*white, .001+.013*orange+.24*white), axis=-1)
    return np.dstack((rgb, alpha)).astype(np.float32)


def sources(i, first=FIRST):
    if not 0 <= i < COUNT:
        raise ValueError(i)
    blend = smooth(COUNT-CROSS, COUNT, i)
    yield first+i, 1.-blend
    if blend:
        yield first+i-COUNT, blend


def blend(samples):
    """Keep dim edges from contaminating the brighter sample during the wrap."""
    total = np.zeros((N, N, 4), dtype=np.float32)
    for pixels, weight in samples:
        a = pixels[..., 3:]*weight
        total[..., :3] += pixels[..., :3]*a
        total[..., 3:] += a
    total[..., :3] /= np.maximum(total[..., 3:], 1e-8)
    return np.rint(np.clip(total, 0., 1.)*255).astype('uint8')


def export(path, dest):
    dest.mkdir(parents=True, exist_ok=False)
    atlas = np.empty((8*N, 8*N, 4), dtype='uint8')
    for i in range(COUNT):
        y, x = divmod(i, 8)
        tile = blend((project(*read(path, k), k), w) for k, w in sources(i))
        if not tile[..., 3].any():
            raise ValueError(f'Empty tile {i}')
        atlas[y*N:(y+1)*N, x*N:(x+1)*N] = tile
    out = dest/'T_cab_opening.png'
    png(out, atlas)
    kit = json.loads(Path(__file__).with_name('cab_fire.json').read_bytes())
    rec = dict(name='cab_opening', unit=kit['unit'], body_sha256=kit['body_sha256'],
               duration_s=COUNT/FPS, loop=True, frames=COUNT, grid=[8, 8], tile_px=N,
               pivot_uv=[.5, 246/N], alpha='straight', order='row-major top left',
               colour='linear emissive', texture=out.name, sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
               pivot_m=to_local(PIVOT), span_m=SPAN, right=[0, -1, 0], up=[0, 0, 1],
               front='-Y', presentation_only=True)
    (dest/'cab_loop.json').write_text(json.dumps(rec, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    a, b = sys.argv[sys.argv.index('--')+1:]
    export(Path(a), Path(b))
