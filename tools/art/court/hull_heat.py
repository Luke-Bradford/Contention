"""Bake one fire and soot field from the looping Mantaflow wreck study."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from fire_volume import load, smooth
from hull_fire import DIMS, NAME, SIZE, TILES


def grade(frame):
    """Input is ZYX. Recentre the foot. Leave a clear wall on every side."""
    if frame.shape != (64, 48, 56) or frame.dtype != np.uint8:
        raise ValueError('Expected the R8 crown field')
    x, y, z = SIZE
    q = frame[:z, 1:y+1, 3:x+3].astype('f')/255.
    k, j, i = np.ogrid[:z, :y, :x]
    rim = np.minimum(np.minimum(i, x-1-i), np.minimum(j, y-1-j))
    q *= smooth(0, 4, rim)*smooth(0, 6, z-1-k)*smooth(0, 2, k)
    # The hot sheet sheds a veil of colder soot. Light reaching a sample
    # from above passes through the same gas as the visible flame.
    hot = smooth(.087, .235, q)
    gold = smooth(.23, .78, q)
    soot = smooth(.013, .115, q)*(1.-hot)
    extinction = .14*soot + .42*hot + .44*gold
    sky = np.exp(-.7*(np.cumsum(extinction[::-1], axis=0)[::-1]-.5*extinction))
    # Store the square root of premultiplied coefficients. Interpolate in
    # optical space in the shader. Empty space contributes no light.
    data = np.stack((hot, gold, (1.-hot)*sky, np.ones_like(q)), axis=-1)
    return np.rint(255*np.sqrt(data*extinction[..., None])).astype(np.uint8)


def radiation(field):
    """Relative radiant power and height of the luminous gas at full strength."""
    hot, gold = np.moveaxis((field[..., :2].astype(float)/255.)**2, 3, 0)
    # The aperture confines the core. Weight each layer by its expanding cross section.
    n = (np.arange(SIZE[2])+.5)/SIZE[2]
    width = .44+.56*smooth(.015, .33, n)
    layers = ((hot+2.*gold).sum(axis=(1, 2)) * width**2)
    if layers.sum() <= 0:
        raise ValueError('Dark frame')
    return layers.sum(), float(layers@n/layers.sum())


def pulses(samples):
    """Keep the existing 0.75..1 light gain. Bridge 63 to 0 just like the material."""
    power, altitude = np.asarray(samples).T
    if (power.shape != (64,) or not np.isfinite(samples).all() or np.min(power) <= 0
            or np.ptp(power) == 0 or np.min(altitude) <= 0 or np.max(altitude) >= 1):
        raise ValueError('Invalid pulses')
    gains = .75+.25*(power-power.min())/np.ptp(power)
    return [{'gain': round(float(g), 6), 'rise': round(float(h), 6)} for g, h in zip(gains, altitude)]


def atlas(frames):
    if frames.shape != (64, 64, 48, 56) or frames.dtype != np.uint8:
        raise ValueError('Expected 64 crown frames')
    x, y, z = SIZE
    width, height, depth = DIMS[NAME]
    volume = np.empty((depth, height, width, 4), np.uint8)
    light = []
    for n, frame in enumerate(frames):
        field = grade(frame)
        if not field[..., 0].any() or not field[..., 2].any():
            raise ValueError(f'Empty flame or soot at frame {n}')
        light.append(radiation(field))
        a, b, c = n%4*x, n//4%4*y, n//16*z
        volume[c:c+z, b:b+y, a:a+x] = field
    # UE Source2D takes consecutive Z slices left to right, then down.
    return volume.reshape(depth//TILES, TILES, height, width, 4).transpose(
        0, 2, 1, 3, 4).reshape(depth//TILES*height, TILES*width, 4), pulses(light)


def bake(volume, out):
    path = out/f'T_{NAME}.png'
    glow = out/'hull_light.json'
    if not out.is_dir() or path.exists() or glow.exists():
        raise ValueError('Expected fresh output directory')
    sheet, light = atlas(load(volume)['crown'])
    with path.open('xb') as stream:
        Image.fromarray(sheet).save(stream, format='PNG')
    with glow.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(light, stream, separators=(',', ':'))
    for file in (path, glow):
        print(sha256(file.read_bytes()).hexdigest(), file.name)


if __name__ == '__main__':
    source, target = sys.argv[1:]
    bake(Path(source), Path(target))
