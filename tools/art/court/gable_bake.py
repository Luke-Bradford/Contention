"""Convert the 3D rafter fire to one tile-safe UE volume and six contact profiles."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from column_bake import frames, FRAMES, smooth
from hearth_bake import encode
from mg_output import release

SIZE = (64, 48, 32)
DOMAIN = (64, 48, 64)
FPS = 24


def downsample(d):
    nx, ny, nz = DOMAIN
    if d.shape != (nx*2, ny*2, nz*2) or not np.isfinite(d).all():
        raise ValueError('Invalid fire field')
    return d.reshape(nx, 2, ny, 2, nz, 2).mean((1, 3, 5))


def read(path, step):
    import openvdb

    shape = tuple(2*n for n in DOMAIN)
    result = []
    for name in ('flame', 'temperature', 'density'):
        field = openvdb.read(str(path), name)
        lo, hi = field.evalActiveVoxelBoundingBox()
        if min(lo) < 0 or np.any(np.asarray(hi) >= shape) or not np.allclose(field.transform.voxelSize(), step):
            raise ValueError(f'Unexpected domain {path}')
        a = np.zeros(shape, 'f')
        field.copyToArray(a)
        result.append(downsample(a)[:, :, :SIZE[2]])
    return np.stack(result, axis=-1)


def transfer(d):
    # Bake emitted energy, so the frame interpolation mixes light even at the seam.
    f, t, smoke = np.moveaxis(d, -1, 0)
    nx, ny, nz = SIZE
    x, y, z = np.ogrid[:nx, :ny, :nz]
    pad = smooth(np.minimum(x, nx-1-x)/4.)*smooth(np.minimum(y, ny-1-y)/4.)
    pad = pad*smooth(z/5.)*smooth((nz-1-z)/5.)
    fire = pad*smooth(f*1.33)*(.36+.64*smooth(t*.43))
    core = fire*smooth((f-.36)*1.65)
    haze = pad*smooth(t*.37)*np.clip(5*smoke, 0, 1)
    extinction = np.clip(.73*fire+.27*haze, 0, 1)
    return np.stack((fire, core, haze, extinction), axis=-1).astype('f')


def section(i):
    if not 0 <= i < FRAMES:
        raise ValueError('No such fire frame')
    return tuple(slice(c*n, (c+1)*n) for c, n in zip((i%4, (i//4)%4, i//16), SIZE))


def solve(folder, out):
    """Run in Blender with OpenVDB, using the output of gable_gas.py."""
    from gable_gas import LAST, SHAPE, STEP, FPS as rate

    if rate != FPS or FRAMES != 64 or SHAPE != tuple(n*2 for n in DOMAIN):
        raise ValueError('Unexpected timeline or grid')
    field = np.zeros(tuple(n*4 for n in SIZE)+(4,), 'u1')
    peak = 0.
    for i in range(FRAMES):
        a = sum(transfer(read(folder/'data'/f'fluid_data_{f:04}.vdb', STEP))*w for f, w in frames(i, LAST))
        peak = max(peak, float(a.max()))
        field[section(i)] = encode(a)
    print('Peak before encoding', peak)
    with out.open('xb') as stream:
        np.save(stream, field, allow_pickle=False)


def slices(field):
    if field.shape != tuple(n*4 for n in SIZE)+(4,) or field.dtype != np.uint8:
        raise ValueError('Incorrect field dimensions or encoding')
    x, y, z, _ = field.shape
    rows = z//16
    return field.transpose(2, 1, 0, 3).reshape(rows, 16, y, x, 4).transpose(
        0, 2, 1, 3, 4).reshape(rows*y, 16*x, 4)


def examine(field):
    # Front view integrated along Y. Compare every frame step, including the wrap, with the median.
    views = []
    for i in range(FRAMES):
        a = field[section(i)]
        for axis in range(3):
            if np.take(a, (0, -1), axis=axis).any():
                raise ValueError(f'Cut fire at {i}')
        views.append((a[..., 0].astype('f')/255)**2)
    views = np.array(views).sum(2)
    power = views.mean((1, 2))
    delta = np.abs(views-np.roll(views, 1, axis=0)).mean((1, 2))
    print('Min/median/max energy and median/seam change', np.round(
        [power.min(), np.median(power), power.max(), np.median(delta), delta[0]], 5))
    if power.min() <= 0 or delta.min() <= 0 or delta.max() > 2.5*np.median(delta):
        raise ValueError('Empty, frozen or broken loop')
    return np.round(power.astype(float)/power.max(), 4).tolist()


def publish(field_path, root, out):
    from PIL import Image
    from gable_bed import atlas
    from ruin_burn import SOURCE

    field = np.load(field_path, allow_pickle=False)
    light = examine(field)
    contacts, beds = atlas(root)
    with release(out) as folder:
        files = {}
        for name, a in [('T_Gable.png', slices(field)), ('T_GableBed.png', beds)]:
            path = folder/name
            Image.fromarray(a).save(path)
            files[name] = sha256(path.read_bytes()).hexdigest()
        record = dict(source_sha256=SOURCE, textures=files, frame_xyz=SIZE, fps=FPS,
                      flux=light, contacts=contacts)
        raw = (json.dumps(record, indent=2)+'\n').encode()
        (folder/'gable.json').write_bytes(raw)
        print(sha256(raw).hexdigest(), files)


if __name__ == '__main__':
    if '--' in sys.argv:
        solve(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
    else:
        publish(*(Path(s) for s in sys.argv[1:]))
