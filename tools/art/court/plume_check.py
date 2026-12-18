"""Sample the pinned source alpha before compression. UE checks the compiled material separately."""
from hashlib import sha256
import json
from math import cos, radians, sin, tan
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from column_bake import cell, FRAMES, SHEET, SIZE
from column_check import unpack
from plume import NEAR, DISTANT, METRIC, MIN_RATE

DIMS = np.array((18., 18., 32.))


def sightlines(height, lean, heading, top, seed):
    """Target points inside the smoke so that each ray also exists after the top rises."""
    eye_z = height-5.
    distance = eye_z/tan(radians(42.17779 if height == 40 else 52.78174))
    eye = np.array((distance*cos(heading)+9., distance*sin(heading)+9., eye_z))
    points = np.random.default_rng(seed).uniform(0., (18., 18., top), size=(4800, 3))
    points[:, 0] += lean*points[:, 2]
    ray = points-eye
    ray /= np.linalg.norm(ray, axis=1)[:, None]
    # LOD uses the full back face of the enclosing cube, even at ignition.
    extent = DIMS + (32.*lean, 0., 0.)
    rear = np.maximum(-eye/ray, (extent-eye)/ray).min(axis=1)
    eye[0] -= lean*eye[2]
    ray[:, 0] -= lean*ray[:, 2]
    return eye, ray, rear


def intervals(start, ray, span, lod, mode):
    """Clip the two outer intervals. The metric weights Z by the XY to Z voxel pitch ratio."""
    if np.any(span <= 0.) or not np.isfinite(span).all():
        raise ValueError('Expected finite positive spans')
    bias = np.zeros_like(span)
    if mode == 'legacy':
        count = np.clip(np.ceil(span*(1.42-.58*lod)), 5, 36.-16*lod).astype(int)
        stride = span/count
    elif mode == 'fine':
        count = np.ceil(span/.17).astype(int)
        stride = span/count
    elif mode == 'plume':
        direction = ray*METRIC/DIMS
        speed2 = (direction**2).sum(1)
        rate = np.sqrt(np.maximum(MIN_RATE**2, speed2))
        stride = np.minimum((NEAR+(DISTANT-NEAR)*lod)/rate, np.maximum(.5, span*.25))
        offset = ((start/DIMS-.5)*METRIC*direction).sum(1)/np.maximum(1e-6, speed2)
        bias = np.mod(offset, stride)
        count = np.ceil((span+bias)/stride).astype(int)
    else:
        raise ValueError(mode)
    k, i = np.nonzero(np.arange(count.max()) < count[:, None])
    t = i*stride[k]-bias[k]
    lo = np.maximum(0., t)
    width = np.maximum(0., np.minimum(span[k], t+stride[k])-lo)
    return k, lo+.5*width, width


def opacity(alpha, rays, top, mode):
    eye, ray, rear = rays
    a, b = -eye/ray, (np.array([18., 18., top])-eye)/ray
    enter = np.maximum(0., np.minimum(a, b).max(axis=1))
    leave = np.maximum(a, b).min(axis=1)
    start = eye+ray*enter[:, None]
    lod = np.clip((rear-65.)/90., 0., 1.)
    k, mid, width = intervals(start, ray, leave-enter, lod*lod*(3-2*lod), mode)
    pos = start[k]+ray[k]*mid[:, None]
    z = pos[:, 2]
    foot = np.clip((z+.001)/1.401, 0., 1.)
    fade = foot*foot*(3-2*foot)*np.clip((top-z)/2.5, 0., 1.)
    grid = np.clip(pos*SIZE/DIMS-.5, 0., np.asarray(SIZE)-1)
    lo = np.minimum(grid.astype(int), np.asarray(SIZE)-2)
    i, j, l = lo.T
    x, y, w = (grid-lo).T
    value = np.zeros_like(width)
    for u in (0, 1):
        for v in (0, 1):
            weight = (x if u else 1-x)*(y if v else 1-y)
            value += weight*((1-w)*alpha[i+u, j+v, l]+w*alpha[i+u, j+v, l+1])
    # No early exit in this estimate. Isolate quadrature error from the opacity cutoff.
    return 1-2**(-np.bincount(k, weights=2.1*value**2*width*fade))


def check(folder):
    release = json.loads(Path(__file__).with_name('column_release.json').read_bytes())
    source = folder/SHEET
    if sha256(source.read_bytes()).hexdigest() != release['sha256'][SHEET]:
        raise ValueError('Expected the pinned smoke field')
    with Image.open(source) as png:
        field = unpack(np.asarray(png))[..., 3]
    for height in (40, 150):
        cases = []
        for seed, (lean, heading, top) in enumerate(((0., 0., 31.), (.45, 2., 12.), (1.25, 0., 19.),
                                                     (1.25, 2.8, 23.), (.8, 1.57, 8.), (.7, 1., 27.))):
            rays = sightlines(height, lean, heading, top, seed)
            i = (seed*13) % FRAMES
            alpha = (.27*field[cell(i)]+.73*field[cell((i+1) % FRAMES)])/255.
            cases.append([[opacity(alpha, rays, top+lift, name) for lift in (0., .08)]
                          for name in ('fine', 'legacy', 'plume')])
        fine, legacy, plume = np.swapaxes(np.asarray(cases), 0, 1)
        for name, result in [('legacy', legacy), ('plume', plume)]:
            err = result-fine
            motion = np.abs(err[:, 1]-err[:, 0])
            print(height, name, 'mean / p99 absolute opacity error, mean change error',
                  np.round([np.abs(err).mean(), np.quantile(np.abs(err), .99), motion.mean()], 7))


if __name__ == '__main__':
    check(Path(sys.argv[1]))
