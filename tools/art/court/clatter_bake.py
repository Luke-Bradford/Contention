"""Short, ground-hugging volume for the moving edge of a falling LTV door."""
from pathlib import Path

import numpy as np
from PIL import Image

from column_bake import sample, smooth
from mg_output import release
from muzzle_bake import atlas, block, encode
from muzzle_check import unpack

DIMS = (48, 32, 16)


def density(i, noise):
    if not 0 <= i < 64:
        raise ValueError('frame outside panel landing')
    t = i/63.
    x, y, z = ((a.astype('f')+.5)/16.-p for a, p in zip(
        np.ogrid[tuple(slice(n) for n in DIMS)], (1., 1., .0625)))
    # The fastest grains skim forward, lighter dirt lags and lifts in eddies.
    run = 1.-np.exp(-4.*t)
    a = x-.47*run
    b = y+.047*run
    c = z-.25*t
    curl = sample(noise, 4*a, 4*b, 5*c, True)
    grit = sample(noise, 9*a+7, 10*b, 8*c+8, True)
    grain = sample(noise, 17*a, 15*b+9, 15*c, True)
    dx = x+(.014+.043*run)*curl
    dy = y+(.011+.037*run)*grit
    dz = z+(.009+.032*run)*curl
    field = np.zeros(DIMS, 'f')
    for speed, side, height, weight, radius in (
            (.38, -.08, .24, 1.24, 1.), (.86, .19, .13, .92, .83),
            (-.17, .16, .24, .62, .76), (.12, -.37, .36, .64, .71),
            (1.22, -.23, .09, .57, .57), (.71, -.14, .48, .48, .51)):
        r = radius*(.105+.115*run+.09*t)
        u = (dx-speed*run)/(r*1.27)
        v = (dy-side*run)/(r*.85)
        w = (dz-.041-height*run*(.62+.38*t))/(r*.72)
        field += weight*np.exp(-.82*(u*u+v*v+w*w))
    field *= np.clip(1.+.32*curl+.29*grit+.13*grain, .04, 1.65)
    # Leave the outer margin empty for wind translation and trilinear filtering.
    field *= smooth((np.minimum(x+1., 2.-x)-.22)/.21)*smooth((.83-np.abs(y))/.17)
    return field*(1.24*smooth(t/.049)*(1.-smooth((t-.07)/.93))**1.5)


def bake(out):
    noise = np.random.default_rng(907).standard_normal((32,)*3, dtype='f')
    volume = np.empty(tuple(4*n for n in DIMS)+(4,), 'u1')
    for i in range(64):
        volume[block(i, DIMS)] = encode(density(i, noise))
    with release(Path(out)) as folder:
        path = folder/'T_Clatter.png'
        Image.fromarray(atlas(volume)).save(path)
        with Image.open(path) as sheet:
            if not np.array_equal(volume, unpack(np.asarray(sheet), DIMS)):
                raise ValueError('dust sheet changed on disk')
