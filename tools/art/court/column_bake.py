"""Convert the roof smoke solve to a looping UE volume. Blender writes the field, Python the PNG."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mg_output import release

SIZE = (48, 48, 64)
FRAMES = 64
CROSS = 16
FPS = 12
SHEET = 'T_RoofSlices.png'


def smooth(x):
    q = np.clip(x, 0., 1.)
    return q*q*(3-2*q)


def frames(i, last):
    if not 0 <= i < FRAMES:
        raise ValueError(i)
    t = smooth((i-(FRAMES-CROSS))/(CROSS-1))
    f = last-FRAMES+1+i
    if t < 1.:
        yield f, 1.-t
    if t > 0.:
        yield f-FRAMES, t


def density(path, shape, step):
    import openvdb

    g = openvdb.read(str(path), 'density')
    if not np.allclose(g.transform.voxelSize(), step):
        raise ValueError(f'Changed spacing {path}')
    lo, hi = g.evalActiveVoxelBoundingBox()
    if min(lo) < 0 or np.any(np.array(hi) >= shape):
        raise ValueError(f'Changed domain {path}')
    d = np.zeros(shape, 'f')
    g.copyToArray(d)
    if not np.isfinite(d).all() or d.min() < 0 or d.max() <= 0:
        raise ValueError(path)
    return d


def restrict(d):
    """Downsample the lower 20.48 m and remove diffuse wisps at the domain walls."""
    nx, ny, nz = SIZE
    small = d[:, :, :nz*2].reshape(nx, 2, ny, 2, nz, 2).mean((1, 3, 5))
    x, y, z = np.ogrid[:nx, :ny, :nz]
    border = np.minimum(np.minimum(x, nx-1-x), np.minimum(y, ny-1-y))
    fade = smooth((border-1)/7.)*smooth(z/3.)*smooth((nz-1-z)/10.)
    # Dissolving soot needs less extinction near the hot vent and more in the entrained folds.
    return (small**.72 * fade * (.82+.18*smooth(z/24.))).astype('f')


def sample(a, x, y, z, wrap=False):
    """Vectorised volume lookup. Only the travelling turbulence field repeats."""
    indices = []
    for p, n in zip((x, y, z), a.shape):
        if not wrap:
            p = np.clip(p, 0, n-1)
        i = np.floor(p).astype('i')
        t = p-i
        indices.append((i % n, (i+1) % n, smooth(t) if wrap else t))
    (x0, x1, u), (y0, y1, v), (z0, z1, w) = indices

    def layer(k):
        bottom = a[x0, y0, k]*(1-u)+a[x1, y0, k]*u
        top = a[x0, y1, k]*(1-u)+a[x1, y1, k]*u
        return bottom*(1-v)+top*v

    return layer(z0)*(1-w)+layer(z1)*w


def entrain(d, phase):
    """Fold air into the plume. Carry detail upwards continuously through the loop seam."""
    if d.shape != SIZE:
        raise ValueError(f'Expected {SIZE} smoke field, got {d.shape}')
    nx, ny, nz = SIZE
    cx, cy = (nx-1)/2, (ny-1)/2
    x, y, z = np.ogrid[:nx, :ny, :nz]
    rng = np.random.default_rng(714)

    def eddy(n, rate, bend=0.):
        a = rng.standard_normal((n, n, n), dtype='f')
        return sample(a, (x+bend)*n/52, (y+bend)*n/52, z*n/58-phase*n*rate, True)

    # Avoid shrinking the head during the overlap of a taller and a shorter plume.
    mass = np.cumsum(d.sum(axis=(0, 1)))
    top = np.interp(.977*mass[-1], mass, np.arange(len(mass)))
    swirl = eddy(5, 1)
    broad = eddy(7, 1, 2.6*swirl)
    rolls = eddy(13, 1, 1.6*broad+2.1*swirl)
    fine = eddy(24, 1, 1.1*rolls+2.*broad)
    width = np.clip(.51+.45*smooth(z/41)+.096*swirl+.071*rolls, .31, 1.25)
    lift = smooth(z/15)
    u = cx+(x-cx)/width+lift*(4.8*eddy(4, 1)+1.93*broad)+.81*fine
    v = (cy-1.5)+(y-cy)/width+lift*(3.9*eddy(5, 1)-2.1*rolls)-.66*fine
    # Align the height containing 97.7% of the mass to the same fraction of the cell.
    w = z*(top/(nz*.765625))+lift*(2.7*swirl+2.*broad+1.5*rolls+.9*fine)
    a = sample(d, u, v, w)
    strength = np.clip(1.+.56*broad+.66*rolls+.43*fine, .033, 2.6)
    sides = np.minimum(np.minimum(x, nx-1-x), np.minimum(y, ny-1-y))
    fade = smooth((sides-1)/6)*smooth((nz-1-z)/12)*smooth(z/3)
    return np.clip(a*strength*fade, 0, 1).astype('f')


def visibility(d, axis, backwards=False):
    a = np.flip(d, axis) if backwards else d
    v = np.exp(-.46*(np.cumsum(a, axis=axis)-.5*a))
    return np.flip(v, axis) if backwards else v


def pack(d):
    """R sky plus lateral fill, GB signed directional contrast, A square-root extinction."""
    x0, x1 = visibility(d, 0), visibility(d, 0, True)
    y0, y1 = visibility(d, 1), visibility(d, 1, True)
    sky = visibility(d, 2, True)
    neutral = sky*.52+(x0+x1+y0+y1)*.12
    rgba = np.stack((neutral, .5+.5*(x1-x0), .5+.5*(y1-y0), np.sqrt(d)), axis=-1)
    return np.uint8(np.rint(255*np.clip(rgba, 0, 1)))


def cell(i):
    if not 0 <= i < FRAMES:
        raise ValueError(i)
    return tuple(slice(k*n, (k+1)*n) for k, n in zip((i%4, i//4%4, i//16), SIZE))


def to_sheet(volume):
    # UE Source2D reads the slices across each row, then down. Array order here is X,Y,Z,RGBA.
    x, y, z, channels = volume.shape
    if (x, y, z) != tuple(n*4 for n in SIZE) or channels != 4:
        raise ValueError('Expected a 4 by 4 by 4 stack')
    return volume.transpose(2, 1, 0, 3).reshape(16, 16, y, x, 4).transpose(
        0, 2, 1, 3, 4).reshape(16*y, 16*x, 4)


def solve(folder, raw):
    """Run inside Blender's Python, which supplies bpy, NumPy and OpenVDB."""
    from column_gas import SHAPE, STEP, LAST

    field = np.empty(tuple(4*n for n in SIZE)+(4,), 'u1')
    for i in range(FRAMES):
        d = sum(restrict(density(folder/'data'/f'fluid_data_{f:04}.vdb', SHAPE, STEP))*np.float32(w)
                for f, w in frames(i, LAST))
        field[cell(i)] = pack(entrain(d, i/FRAMES))
    with raw.open('xb') as target:
        np.save(target, to_sheet(field), allow_pickle=False)


def publish(raw, out):
    from PIL import Image

    a = np.load(raw, allow_pickle=False)
    if a.shape != (16*4*SIZE[1], 16*4*SIZE[0], 4) or a.dtype != np.uint8:
        raise ValueError('Wrong sheet')
    with release(out) as stage:
        Image.fromarray(a).save(stage/SHEET)
        record = dict(file=SHEET, sha256=sha256((stage/SHEET).read_bytes()).hexdigest(),
                      frame_xyz=SIZE, count=FRAMES, frames_per_second=FPS, width_m=18, height_m=32)
        (stage/'column.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf8', newline='\n')
        print(record)


if __name__ == '__main__':
    if '--' in sys.argv:
        cache, raw = sys.argv[sys.argv.index('--')+1:]
        solve(Path(cache).resolve(), Path(raw))
    else:
        publish(Path(sys.argv[1]), Path(sys.argv[2]))
