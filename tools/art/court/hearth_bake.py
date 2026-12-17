"""Bake a recessed, volumetric room fire and wall-local soot for #1035 and #1073."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from column_bake import frames, FRAMES, smooth
from mg_output import release

HERE = Path(__file__).resolve().parent
SIZE = (48, 32, 48)
TILE = 128
GRID = 16
FPS = 24


def downsample(d):
    nx, ny, nz = SIZE
    if d.shape != (nx*2, ny*2, nz*2) or not np.isfinite(d).all():
        raise ValueError('Invalid fire field')
    return d.reshape(nx, 2, ny, 2, nz, 2).mean((1, 3, 5))


def read(path, step):
    import openvdb

    shape = tuple(2*n for n in SIZE)
    result = []
    for name in ('flame', 'temperature', 'density'):
        field = openvdb.read(str(path), name)
        lo, hi = field.evalActiveVoxelBoundingBox()
        if min(lo) < 0 or np.any(np.asarray(hi) >= shape) or not np.allclose(field.transform.voxelSize(), step):
            raise ValueError(f'Unexpected domain {path}')
        a = np.zeros(shape, 'f')
        field.copyToArray(a)
        result.append(downsample(a))
    return np.stack(result, axis=-1)


def transfer(d):
    # Bake emitted energy, so the frame interpolation mixes light even at the seam.
    f, t, smoke = np.moveaxis(d, -1, 0)
    nx, ny, nz = SIZE
    x, y, z = np.ogrid[:nx, :ny, :nz]
    pad = smooth(np.minimum(x, nx-1-x)/4.)*smooth(np.minimum(y, ny-1-y)/4.)
    pad = pad*smooth(z/5.)*smooth((nz-1-z)/6.)
    fire = pad*smooth(f*1.33)*(.36+.64*smooth(t*.43))
    core = fire*smooth((f-.36)*1.65)
    haze = pad*smooth(t*.37)*np.clip(5*smoke, 0, 1)
    extinction = np.clip(.73*fire+.27*haze, 0, 1)
    return np.stack((fire, core, haze, extinction), axis=-1).astype('f')


def section(i):
    if not 0 <= i < FRAMES:
        raise ValueError('No such fire frame')
    return tuple(slice(c*n, (c+1)*n) for c, n in zip((i%4, (i//4)%4, i//16), SIZE))


def encode(a):
    """Store sqrt energy in UNORM8. A hot voxel must saturate instead of wrapping."""
    if not np.isfinite(a).all():
        raise ValueError('Nonfinite emission')
    return np.rint(255*np.sqrt(np.clip(a, 0., 1.))).astype('u1')


def solve(folder, out):
    """Run in Blender with OpenVDB, using the output of hearth_gas.py."""
    from hearth_gas import LAST, SHAPE, STEP, FPS as rate

    if rate != FPS or FRAMES != 64 or SHAPE != tuple(n*2 for n in SIZE):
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
    # Front view integrated along Y. Check energy continuity without requiring identical frames.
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
    if power.min() <= 0 or delta.min() <= 0 or delta[0] > 2.5*np.median(delta):
        raise ValueError('Empty, frozen or broken loop')
    return np.round(power.astype(float)/power.max(), 4).tolist()


def stain(piece, i, opening):
    """One independent layer per aperture. No dividing lines between neighbouring plumes."""
    from ruin_burn import grid, noise

    seed = sha256(f'{piece}/{i}'.encode()).digest()[:8]
    rng = np.random.default_rng(int.from_bytes(seed, 'big'))
    u, v = grid(TILE)
    x, z = 4.5*u-.25, 9.4*v-.45
    cx = opening['xz_m'][0]
    width, height = opening['span_m']
    up = z-opening['lintel_m']
    rise = np.maximum(up, 0)
    swirl = noise(rng, u, v, 9)
    chips = noise(rng, u, v, 54)
    ribs = noise(rng, u+.013*swirl, v*.21, 35)
    grain = noise(rng, u, v, 119)
    bend = rng.uniform(-.16, .16)*rise + (.067*swirl+.025*chips)*smooth((up+.2)/.8)
    r = abs(x-cx-bend)/(.52*width+.22*rise)
    tip = rng.uniform(1.45, 2.25)+.33*ribs+.28*swirl+.11*chips
    skirt = smooth((up+.47)/.39)*(1-smooth((r-.31)/.98))
    stripe = skirt*(1-smooth((rise-.12)/np.maximum(.23, tip)))
    # A short return round the jambs and reflected light over the reveals.
    dx = np.maximum(0., abs(x-cx)-width*.5)
    dz = np.maximum(0., np.maximum(up, -height-up))
    dist = np.hypot(dx, dz)
    rim = np.exp(-dist/.125)*smooth((up+height)/height)
    soot = np.maximum(stripe, rim*.82)*(.91+.13*chips+.09*grain+.09*ribs)
    warmth = np.exp(-dist/.216)*(.91+.075*chips)
    return np.stack((soot, warmth, smooth(.52*rise+.09*chips+.11*swirl)), -1)


def publish(raw, contacts, out):
    from PIL import Image
    from ruin_burn import checked, save

    pin = json.loads((HERE/'ruin_fire_release.json').read_bytes())['index_sha256']
    table = json.loads(checked(contacts/'ruin_fire.json', pin))['pieces']
    field = np.load(raw, allow_pickle=False)
    sheet = slices(field)
    light = examine(field)
    marks = np.zeros((GRID*TILE, GRID*TILE, 3), 'f')
    start = {}
    slot = 1
    for piece, row in sorted(table.items(), key=lambda pair: pair[1]['tile']):
        openings = row['openings']
        if len(openings) > 5 or slot+len(openings) > GRID**2:
            raise ValueError('Window capacity')
        if openings:
            start[piece] = slot
        for i, opening in enumerate(openings):
            y, x = divmod(slot, GRID)
            marks[y*TILE:(y+1)*TILE, x*TILE:(x+1)*TILE] = stain(piece, i, opening)
            slot += 1
    if slot != GRID**2:
        raise ValueError('Incomplete set of 255 openings')
    with release(out) as folder:
        file = folder/'T_Embers.png'
        Image.fromarray(sheet).save(file)
        hashes = {file.name: sha256(file.read_bytes()).hexdigest(),
                  'T_Streak.png': save(folder/'T_Streak.png', marks)}
        record = dict(ruin_fire_sha256=pin, textures=hashes, frame_xyz=SIZE, fps=FPS, flux=light, first=start)
        (folder/'hearth.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf8', newline='\n')
        print(hashes)


if __name__ == '__main__':
    if '--' in sys.argv:
        solve(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
    else:
        publish(*(Path(s) for s in sys.argv[1:]))
