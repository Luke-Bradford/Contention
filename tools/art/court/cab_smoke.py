"""Six-way lighting study for the lower column above the damaged roof."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cab_effects import to_local
from cab_fire import FPS, TAIL_CENTRE, TAIL_COUNT, TAIL_SIZE, TAIL_STEP
from cab_loop import COUNT, CROSS, blend, sources
from combat_atlas import N, X, Y, bilinear, png, project, smooth, turbulence

BASE = (2.75, -.91, 2.63)
SPAN = 7.65
FIRST = TAIL_COUNT-COUNT+1
SUFFIXES = ('', '_rlt', '_bbf')


def read(folder, k):
    import openvdb
    grid = openvdb.read(str(folder/f'fluid_data_{k:04}.vdb'), 'density')
    if not np.allclose(grid.transform.voxelSize(), TAIL_STEP):
        raise ValueError('Unexpected outdoor voxel size')
    shape = tuple(round(m/TAIL_STEP) for m in TAIL_SIZE)
    data = np.zeros(shape, 'f')
    grid.copyToArray(data)
    if not np.isfinite(data).all() or data.min() < 0 or not data.any():
        raise ValueError(f'Bad outdoor smoke {k}')
    return data


def shade(data, k):
    # Reuse the optical integration and channel order of the existing smoke kit.
    raw = project(data, None, TAIL_STEP*1.36)
    x = (X+.5-N*.5)*(SPAN/N)
    z = (246.-Y-.5)*(SPAN/N)
    phase = (k-FIRST+CROSS)/COUNT
    dx, dz, grain = turbulence(phase*1.36, 2147)
    # Advect a slow, asymmetric roll through the base. Avoid radial scaling
    # of an entire card, which makes the outline pulse like a single object.
    roll = z*1.64-11.7*phase
    centre = .24*np.sin(roll)+.115*np.cos(.47*roll+phase)
    side = x-centre+dx*.27
    lo = np.array(TAIL_CENTRE)-.5*np.array(TAIL_SIZE)+.5*TAIL_STEP
    # Remove the bulk of the staged lean. The runtime supplies the world wind.
    u = (side*1.22+BASE[0]-.24*z-lo[0])/TAIL_STEP + dx*.27
    v = (z+BASE[2]-lo[2])/TAIL_STEP + dz*1.16
    sample = bilinear(raw, u, v)
    width = 1.21+z*.253+.29*np.sin(roll-1.77)+.19*np.sin(roll*1.96)
    skirt = smooth(.014, 1.14, z-.55*abs(side)+dz*.22)*(1.-smooth(2.76, 6.57, z+dx*.49))
    skirt *= 1.-smooth(width*.36, width, abs(side))
    alpha = np.clip(sample[..., 0]*(.96+.29*grain), 0., 1.)*skirt
    alpha *= smooth(6, 17, np.minimum.reduce((X, Y, N-1-X, N-1-Y)))
    light = np.clip(sample[..., 1:]*(1.+.17*grain[..., None]), 0., 1.)
    top, left, front = light[..., 2], light[..., 1], light[..., 5]
    colour = (.39+.88*top+.29*left+.12*front+.16*grain)[..., None]*[.169, .158, .15]
    return [np.dstack((np.clip(rgb, 0., 1.), alpha)).astype('f')
            for rgb in (colour, light[..., :3], light[..., 3:])]


def export(folder, dest):
    dest.mkdir(parents=True, exist_ok=False)
    sheets = [np.zeros((8*N, 8*N, 4), dtype='uint8') for _ in SUFFIXES]
    for i in range(COUNT):
        frames = [(shade(read(folder, k), k), w) for k, w in sources(i, FIRST)]
        y, x = divmod(i, 8)
        for index, atlas in enumerate(sheets):
            tile = blend((layers[index], weight) for layers, weight in frames)
            if not tile[..., 3].any():
                raise ValueError(f'Empty tile {i}')
            atlas[y*N:(y+1)*N, x*N:(x+1)*N] = tile
    files = {}
    for suffix, sheet in zip(SUFFIXES, sheets, strict=True):
        out = dest/('T_cab_smoke'+suffix+'.png')
        png(out, sheet)
        files[out.name] = sha256(out.read_bytes()).hexdigest()
    kit = json.loads(Path(__file__).with_name('cab_fire.json').read_bytes())
    rec = dict(name='cab_smoke', unit=kit['unit'], body_sha256=kit['body_sha256'],
               duration_s=COUNT/FPS, loop=True, frames=COUNT, grid=[8, 8], tile_px=N,
               pivot_uv=[.5, 246/N], alpha='straight', order='row-major top left',
               colour='sRGB', texture='T_cab_smoke.png', sha256=files,
               data_linear=['T_cab_smoke_rlt.png', 'T_cab_smoke_bbf.png'],
               pivot_m=to_local(BASE), span_m=SPAN, front='-Y', presentation_only=True)
    (dest/'cab_smoke.json').write_text(json.dumps(rec, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    a, b = sys.argv[sys.argv.index('--')+1:]
    export(Path(a), Path(b))
