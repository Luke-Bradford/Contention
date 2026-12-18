"""Project the CPU blast simulation without stretching its silhouette. Run in Blender."""
import json
from math import log1p
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from billow_gas import LAST, RES
from billow_tracer import carry, source
from combat_atlas import N, X, Y, bilinear, png, project, read_frame, smooth
from mg_output import release

NAME = 'smoke_heavy'
FILES = tuple(NAME+s+'.png' for s in ('', '_rlt', '_bbf'))
FRAMES = 64
PIVOT = 246
# One orthographic framing across all frames and all six light directions.
SPAN = .69


def source_time(i):
    """More solver time per exposure at the blast, less in the slow drift."""
    if not 0 <= i < FRAMES:
        raise ValueError(i)
    phase = i/(FRAMES-1)
    return 1+(LAST-1)*log1p(3.*phase)/log1p(3.)


def extinction(i):
    # Avoid four opaque stamps when the Niagara smoke emitter first fires.
    # Thin the medium itself as it cools, so light returns to its interior.
    phase = i/(FRAMES-1)
    # Niagara also fades the last 15%. Keep the thin gas above the
    # atlas quantisation floor until the last, fully transparent frame.
    taper = (1.-smooth(.47, 1., phase))**.70
    # Let the first volley of fragments separate from the impact point.
    # Ease the density in before computing the internal shadows too.
    arrival = .06+.94*smooth(2., 10., i)
    return 28.*smooth(0., .18, phase)*arrival*taper


def directions(density, lo, strength):
    """Six directional integrals in associated form for filtering."""
    if not np.isfinite(density).all() or density.min() < 0.:
        raise ValueError('Invalid smoke density')
    raw = project(density, None, strength/RES)
    raw[..., 1:] *= raw[..., :1]
    scale = SPAN*RES/N
    u = RES/2+(X+.5-N/2)*scale-lo[0]-.5
    v = (PIVOT-Y-.5)*scale-lo[2]-.5
    return bilinear(raw, u, v)


def encode(sample):
    """Return straight sRGB colour and linear RLT/BBF. Use a shared alpha."""
    opacity = sample[..., :1]
    # At vanishing density preserve the colour of an unshadowed edge
    # in the transparent texels too. The game filters straight RGB.
    rgb = sample[..., 1:]
    light = np.divide(rgb, opacity, out=np.ones_like(rgb), where=opacity > 1e-6)
    light = np.clip(light, 0., 1.)
    # Fade the very thin outermost trails clear inside a compressed tile.
    margin = smooth(7., 16., np.minimum.reduce((X, Y, N-1-X, N-1-Y)))
    a = np.clip(margin[..., None]*opacity, 0., 1.)
    right, left, top, bottom, back, front = light.transpose(2, 0, 1)
    # The current shell material consumes only the sRGB fallback. Bake a
    # broad skylight and a weak side key. The emitter supplies a warm tint.
    sky = .145*top+.041*left+.010*right+.006*bottom
    linear = (.011+sky+.018*front+.016*back)[..., None]*np.array([.99, .98, 1.])
    colour = 1.055*linear**(1./2.4)-.055
    planes = (colour, light[..., :3], light[..., 3:])
    return [np.rint(255*np.dstack((plane, a))).astype(np.uint8) for plane in planes]


def gas(cache):
    import openvdb
    inlet = source(RES)
    state = None
    for k in range(1, LAST+1):
        path = cache/'data'/f'fluid_data_{k:04}.vdb'
        density, _, lo = read_frame(cache, RES, k, False)
        grid = openvdb.read(str(path), 'velocity')
        if not np.allclose(grid.transform.voxelSize(), 10./RES):
            raise ValueError(f'Unexpected velocity grid at {path}')
        velocity = np.empty((*density.shape, 3), np.float32)
        grid.copyToArray(velocity, ijk=tuple(map(int, lo)))
        traced, state = carry(density, lo, velocity, inlet, state, k)
        # The low dust is a separate layer. Remove the gas solver's flat
        # contact line as this smoke starts drifting away from the ground.
        height = lo[2]+np.arange(traced.shape[2], dtype='f')+.5
        traced *= smooth(0., 6.+k*.19, height)
        yield traced, lo


def exposure(frames):
    """March through the gas once, retaining just the bracketing samples."""
    lower, upper = next(frames), next(frames)
    end = 2
    for i in range(FRAMES):
        t = source_time(i)
        while end <= t and end < LAST:
            lower, upper = upper, next(frames)
            end += 1
        f = t-(end-1)
        strength = extinction(i)
        a = directions(*lower, strength)
        b = directions(*upper, strength)
        yield encode(a+(b-a)*f)


def coverage(sheets):
    """Check the packed sequence itself, including its gutters through mip 3."""
    size = (8*N, 8*N, 4)
    if len(sheets) != 3 or any(p.shape != size or p.dtype != np.uint8 for p in sheets):
        raise ValueError('Expected three 2048 RGBA atlases')
    alpha = sheets[0][..., 3]
    if any(not np.array_equal(alpha, plane[..., 3]) for plane in sheets[1:]):
        raise ValueError('Six-way opacity mismatch')
    tiles = alpha.reshape(8, N, 8, N).transpose(0, 2, 1, 3)
    if (tiles[..., :8, :].any() or tiles[..., -8:, :].any()
            or tiles[..., :, :8].any() or tiles[..., :, -8:].any()):
        raise ValueError('Smoke touches the guard band')
    # A flat gas floor can cut the puff off well inside the guard band.
    # Bound the mean row-to-row loss over the final 14 vertical steps.
    foot = tiles[..., -15:, :].mean(axis=-1)/255.
    if np.min(np.diff(foot, axis=-1)) < -.01:
        raise ValueError('Abrupt smoke floor')
    mass = tiles.sum(axis=(2, 3)).ravel()/255.
    if mass[0] or mass[-1] or not mass[1:-1].all():
        raise ValueError(f'Check onset, tail or missing frames. Empty tiles {np.flatnonzero(mass == 0.)}')
    return mass


def render(cache, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    sheets = [np.zeros((8*N, 8*N, 4), np.uint8) for _ in FILES]
    for i, tiles in enumerate(exposure(gas(cache))):
        y, x = divmod(i, 8)
        for sheet, tile in zip(sheets, tiles):
            sheet[y*N:(y+1)*N, x*N:(x+1)*N] = tile
        print('Smoke', i, flush=True)
    mass = coverage(sheets)
    print('Peak frame', int(mass.argmax()), 'summed alpha', round(float(mass.sum())), flush=True)
    record = dict(name=NAME, duration_s=8, loop=False, frames=FRAMES, grid=[8, 8],
                  tile_px=N, pivot_uv=[.5, PIVOT/N], alpha='straight', order='row-major top left',
                  colour='sRGB', data_linear=list(FILES[1:]), texture=FILES[0], resolution=RES)
    with release(output) as dest:
        for name, sheet in zip(FILES, sheets):
            png(dest/name, sheet)
        (dest/(NAME+'.json')).write_bytes((json.dumps(record, indent=2)+'\n').encode())


if __name__ == '__main__':
    render(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
