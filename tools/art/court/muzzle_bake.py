"""Terrain dust and thin propellant gas as two one-shot volume flipbooks for #1081."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from column_bake import pack, sample, smooth
from mg_output import release

N = 64
DUST = (128, 128, 12)
GAS = (64, 32, 32)
DX = .1875
SECONDS = (3.25, 63/40)


def age(i, dust):
    if not 0 <= i < N:
        raise ValueError('Frame outside clip')
    # Quadratic time puts half the samples into the first quarter of the dust burst.
    return SECONDS[0]*(i/(N-1))**2 if dust else i/40.


def grid(shape):
    return tuple((v.astype('f')+.5)*DX for v in np.ogrid[tuple(slice(n) for n in shape)])


def dust_frame(t, noise):
    """A decelerating front entrains a patchy bed. The roll sheds a lower, slower wake."""
    x, y, z = grid(DUST)
    x, y = x-9., y-12.
    if t <= .012 or t >= SECONDS[0]:
        return np.zeros(DUST, 'f')
    dt = t-.012
    spread = 1.-np.exp(-dt*6.6)
    front = 5.73*spread + .51*(1.-np.exp(-dt*.9))
    lift = .17+.55*(1.-np.exp(-dt*4.8))
    diff = 1.-np.exp(-dt*1.2)
    # Strong lateral lobes with more throw ahead of the gun. Compress the rear sector.
    radius = np.hypot(x, y)+.001
    u, v = x/radius, y/radius
    scale = .98+.34*u+.059*v*v-.16*u*u
    r = radius/scale
    # Advect irregularities with the leading edge. Closer to the ground, slip over
    # stationary roughness. A cross-section curls upward and back as the front stalls.
    def cloud(a, b, c):
        return sample(noise, a, b, c, wrap=True).astype('f')

    bed = cloud(x*.78, y*.78, 3.7)
    rush = .33*front+.45*t
    a, b = x-u*rush*scale, y-v*rush*scale
    curl = cloud(.67*a, .67*b, z*1.6-.74*t)
    roll = cloud(1.45*a+.4*curl, 1.45*b-.3*curl, 2.15*z-1.4*t)
    fibre = cloud(3.*a, 3.*b, z*3.9-2.1*t)
    lobes = cloud(4.2*u, 4.2*v, 4.+.48*t)
    seam = cloud(15.*u, 15.*v, r*.32-t*.5)
    edge = front*(1.+.062*lobes+.033*seam)+spread*(.28*curl+.13*roll+.11*bed)
    width = .28+.42*spread+.84*diff
    height = np.maximum(.18, lift*(1.+.26*curl+.19*roll+.10*lobes))
    q = z/height
    distance = r-edge + .59*spread*(q-.57)**2
    concentration = np.exp(-.5*(distance/width)**2)
    roller = np.exp(-2.6*(q-.49)**2)*concentration
    wake = smooth((edge+.28-r)/(width*1.8))*smooth(r/(.42*front+.2))
    wake = wake*np.exp(-2.2*q*q)*(.23+.17*diff)
    grain = .98+.36*bed+.42*curl+.34*roll+.22*fibre+.26*lobes+.26*seam
    ragged = np.clip(grain, .025, 1.9)**1.37
    load = (.59+.28*u)*smooth(dt/.072)*np.exp(-dt*.71)
    load *= 1.-smooth((t-1.75)/1.5)
    d = (roller+wake)*ragged*load
    # Diffusion in the tail fills the wake. Fast wisps disperse before hitting the box.
    d += diff*diff*load*(.12+.13*bed).clip(0., .38)*np.exp(-q*q)*smooth((edge-r)/3.)
    d *= 1.-smooth((np.hypot(x-1.6, y)-8.2)/2.1)
    return d.astype('f')


def gas_frame(d, t):
    """Combustion gas has its own shorter clock and no ground pigment."""
    if t <= 0 or t >= SECONDS[1]:
        return np.zeros(GAS, 'f')
    if d.shape != GAS or not np.isfinite(d).all() or d.min() < 0:
        raise ValueError('Invalid gas grid')
    x, y, z = grid(GAS)
    # Stretch along the jet as it leaves the barrel and let the warm tail climb.
    forward = 1.+.66*smooth(t/.26)
    rx = ((x-1.5)/forward+1.5)/DX-.5
    ry = (y-3.)/.93/DX+15.5
    rz = ((z-2.25-.65*t)/.77+2.25)/DX-.5
    a = sample(d, rx, ry, rz)
    return (a*.85*np.exp(-t*1.7)*(1.-smooth((t-.86)/.715))).astype('f')


def encode(d):
    if not np.isfinite(d).all():
        raise ValueError('Nonfinite density')
    # One empty sample at all six faces, even at the bottom of the ground layer.
    # Reuse the roof bake's five integrated light paths and signed lateral responses.
    pad = 1.
    for v, n in zip(np.ogrid[tuple(slice(n) for n in d.shape)], d.shape):
        pad = pad*smooth(np.minimum(v, n-1-v)/min(4., n/7.))
    return pack(np.clip(d*pad, 0., 1.).astype('f'))


def block(i, shape):
    if not 0 <= i < N:
        raise ValueError('Invalid volume index')
    return tuple(slice(j*n, (j+1)*n) for j, n in zip((i%4, i//4%4, i//16), shape))


def atlas(volume):
    x, y, z, c = volume.shape
    if c != 4 or z % 8 or volume.dtype != np.uint8:
        raise ValueError('Bad volume layout')
    return volume.transpose(2, 1, 0, 3).reshape(z//8, 8, y, x, c).transpose(
        0, 2, 1, 3, 4).reshape(z//8*y, 8*x, c)


def bake(fields, dest):
    from PIL import Image

    if fields.shape != (N, *GAS):
        raise ValueError('Invalid simulation dimensions')
    rng = np.random.default_rng(1081)
    noise = rng.standard_normal((48, 48, 48), dtype='f')
    records = {}
    with release(dest) as out:
        for name, shape, seconds in zip(('Lift', 'Jet'), (DUST, GAS), SECONDS):
            vol = np.empty(tuple(4*n for n in shape)+(4,), 'u1')
            for i in range(N):
                t = age(i, shape == DUST)
                d = dust_frame(t, noise) if shape == DUST else gas_frame(fields[i], t)
                vol[block(i, shape)] = encode(d)
            p = out/f'T_{name}.png'
            Image.fromarray(atlas(vol)).save(p)
            records[name] = dict(sha256=sha256(p.read_bytes()).hexdigest(), voxels=shape,
                                 duration_s=seconds, frames=N, metres_per_voxel=DX)
        # Default neutral G8 asset. Only the host's live terrain atlas supplies a profile.
        Image.new('L', (256, 256), 128).save(out/'T_Bed.png')
        records['Bed'] = dict(sha256=sha256((out/'T_Bed.png').read_bytes()).hexdigest(),
                              side=256, tile=32)
        index = out/'bore.json'
        index.write_text(json.dumps(records, indent=2)+'\n', encoding='utf8', newline='\n')
        print('Index', sha256(index.read_bytes()).hexdigest())


if __name__ == '__main__':
    bake(np.load(sys.argv[1], allow_pickle=False), Path(sys.argv[2]))
