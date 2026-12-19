"""Turn the transient OpenVDB cache into a linear UE volume in Blender."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from billow_tracer import trilinear
from brew import DIMS, FRAMES, NAME, SIDE, TILES
from brew_gas import DOMAIN, LAST, RES
from combat_atlas import png, read_frame, smooth
from hull_fire import WIDTH
from mg_output import release


def shade(density, temperature, flame, frame):
    """ZYX. Filter coefficients associated with density across time and space."""
    if frame not in range(FRAMES) or any(
            m.shape != (SIDE,)*3 or not np.isfinite(m).all() for m in (density, temperature, flame)):
        raise ValueError('Expected finite cubic gas frames')
    z, y, x = np.ogrid[:SIDE, :SIDE, :SIDE]
    radius = np.hypot(x+.5-SIDE/2, y+.5-SIDE/2)
    edge = (smooth(0., 2., z)*smooth(0., 4., SIDE-1-z)*smooth(0., 5., SIDE/2-.5-radius))
    # Radiant pockets remain inside the cooler envelope after the fuel is gone.
    active = smooth(.03, .73, flame)
    heat = np.maximum(active, smooth(.58, 1.86, temperature))
    heat *= 1.-smooth(13., 36., frame)
    yellow = smooth(1.53, 2.95, temperature)*heat
    smoke = smooth(.002, .14, density)
    load = np.maximum(smoke*.86, active)*edge*(1.-smooth(27., FRAMES-1., frame))
    sky = np.exp(-.23*(np.cumsum(load[::-1], axis=0)[::-1]-.5*load))
    mix = np.stack((heat, yellow, (1.-heat)*sky, np.ones_like(load)), axis=-1)
    return np.rint(255.*np.sqrt(mix*load[..., None])).astype(np.uint8)


def sample(folder, frame):
    import openvdb

    density, flame, corner = read_frame(folder, RES, frame+1, True)
    temperature = np.zeros_like(density)
    source = str(folder/'data'/f'fluid_data_{frame+1:04}.vdb')
    openvdb.read(source, 'temperature').copyToArray(temperature, ijk=tuple(map(int, corner)))
    # An early pressure surge followed by the slower lift of the cooling shell.
    z, y, x = np.indices((SIDE,)*3, dtype='f')+.5
    expansion = 1.+.27*(1.-smooth(8., 25., frame))
    up = 1.1+smooth(4., 26., frame)*.26
    lift = 1.55*smooth(15., 47., frame)
    x, y = (x-SIDE/2)/expansion, (y-SIDE/2)/expansion
    z = (z-lift*SIDE/WIDTH)/up
    xyz = np.stack([x, -y, z], axis=-1).reshape(-1, 3)
    points = xyz*(WIDTH*RES/(DOMAIN*SIDE)) + np.array([RES/2, RES/2, 0], 'f')-.5-corner
    grids = [trilinear(a, points).reshape((SIDE,)*3) for a in (density, temperature, flame)]
    return shade(*grids, frame)


def atlas(frames):
    x, y, z = DIMS[NAME]
    out = np.empty((z, y, x, 4), dtype=np.uint8)
    count = 0
    for n, field in enumerate(frames):
        if (n >= FRAMES or field.shape != (SIDE, SIDE, SIDE, 4) or field.dtype != np.uint8
                or (n < FRAMES-1 and not field[..., 3].any()) or (n == FRAMES-1 and field.any())):
            raise ValueError(f'Invalid ignition frame {n}')
        a, b, c = n%4*SIDE, n//4%4*SIDE, n//16*SIDE
        out[c:c+SIDE, b:b+SIDE, a:a+SIDE] = field
        count += 1
    if count != FRAMES:
        raise ValueError('Incomplete ignition')
    return out.reshape(z//TILES, TILES, y, x, 4).transpose(0, 2, 1, 3, 4).reshape(z//TILES*y, TILES*x, 4)


def bake(folder, target):
    with release(target) as tmp:
        sheet = atlas(sample(folder, i) for i in range(LAST))
        dest = tmp/f'T_{NAME}.png'
        png(dest, sheet)
        print(sha256(dest.read_bytes()).hexdigest(), dest.name, flush=True)


if __name__ == '__main__':
    cache, output = sys.argv[sys.argv.index('--')+1:]
    bake(Path(cache).resolve(), Path(output).resolve())
