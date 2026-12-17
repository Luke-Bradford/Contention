"""Private source checks for #904. Estimate filtered response before UE compression and exposure."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import mg_burst as mg
import mg_cuts as sound


def load_tiles(path):
    with Image.open(path) as image:
        if image.mode != 'RGBA' or image.size != (2048, 2048):
            raise ValueError('Expected 8 x 8 RGBA tiles')
        return np.asarray(image).reshape(8, 256, 8, 256, 4).transpose(0, 2, 1, 3, 4).reshape(64, 256, 256, 4)


def inspect_sheet(path):
    a = load_tiles(path)
    alpha = a[..., 3]
    if len({x.tobytes() for x in alpha}) != 64 or alpha[:, mg.EDGE == 0].any():
        raise ValueError('Repeated tile or cropped edge')
    shots = alpha[:60].reshape(10, 6, -1)
    if (shots[:, 0].max(axis=1).min() < 240
            or np.any(shots[:, -1].mean(axis=1) > .18*shots[:, 1].mean(axis=1))):
        raise ValueError('Missing initial flash or persistent tail')
    return a.astype('f')/255


def response(tiles, width, height):
    # Fixed grid of subpixel translations and rotations. Approximate the material on square pixels.
    worst = np.full(len(tiles), np.inf)
    for angle in np.radians([0., 22.5, 45., 67.5]):
        c, s = np.cos(angle), np.sin(angle)
        footprint = 256*max(math.hypot(c/width, s/height), math.hypot(s/width, c/height))
        level = np.clip(math.log2(footprint), 0, 5)
        border = .501*2**math.ceil(level)/256
        extent = math.ceil(math.hypot(width, height)/2)+1
        ph = np.arange(4)*.25
        xy = np.arange(-extent, extent+1)
        x, y = np.meshgrid(xy, xy)
        u, v = np.meshgrid(ph, ph)
        x = x.ravel()-u.reshape(-1, 1)
        y = y.ravel()-v.reshape(-1, 1)
        uv = np.stack(((x*c+y*s)/width+.5, (y*c-x*s)/height+.5))
        inside = np.all((uv >= 0) & (uv < 1), axis=0)

        def bilinear(lod):
            step = 2**lod
            n = 256//step
            mip = tiles.reshape(-1, n, step, n, step, 4).mean(axis=(2, 4))
            p = np.clip(uv, border, 1-border)*n-.5
            i, j = np.floor(p).astype(int)
            if min(i.min(), j.min()) < 0 or max(i.max(), j.max()) >= n-1:
                raise ValueError('Neighbouring tile sampled')
            a, b = (p[0]-i)[..., None], (p[1]-j)[..., None]
            top = mip[:, j, i]*(1-a)+mip[:, j, i+1]*a
            low = mip[:, j+1, i]*(1-a)+mip[:, j+1, i+1]*a
            return top*(1-b)+low*b

        frac = level-math.floor(level)
        rgba = bilinear(math.floor(level))
        if frac:
            rgba += frac*(bilinear(math.ceil(level))-rgba)
        luma = (rgba[..., :3] @ [.2126, .7152, .0722])*rgba[..., 3]*inside
        worst = np.minimum(worst, luma.max(axis=2).min(axis=1))
    return worst


def check(root, previous=None):
    doc = json.loads((root/'burst.json').read_bytes())
    path = root/mg.FILE
    if doc.pop('sha256') != hashlib.sha256(path.read_bytes()).hexdigest() or doc != json.loads(json.dumps(mg.layout())):
        raise ValueError('Atlas or playback metadata changed')
    audio = root/'shot_mg'
    cuts = json.loads((audio/'cuts.json').read_bytes())
    if cuts['source_digest'] != sound.INPUTS or cuts['gap_ms'] != sound.GAP_MS or cuts['rate'] != sound.RATE:
        raise ValueError('Audio inputs or timing changed')
    offsets = []
    for layer in sound.LAYERS:
        for i in range(len(sound.CUTS)):
            key = f'{layer}/single/mg_{layer}_{i}.wav'
            raw = (audio/key).read_bytes()
            peaks = sound.measure(sound.read(raw))
            if cuts['files'][key] != dict(sha256=hashlib.sha256(raw).hexdigest(), peaks_ms=peaks):
                raise ValueError(key)
            offsets.extend(t-k*sound.GAP_MS for k, t in enumerate(peaks))
    print(f'{len(offsets)} transient offsets {min(offsets):.2f} to {max(offsets):.2f} ms')
    tiles = inspect_sheet(path)
    if previous:
        old = load_tiles(previous).astype('f')/255
    # Minimum flash scale, horizontal FOV 90 degrees, central target on level ground.
    for height, distance in ((40, 60), (150, 190)):
        for screen in (1280, 1920):
            size = max(3, .5*.8*1.1*min(5, max(1, distance/40))*screen/(2*distance))
            bounds = response(tiles[:60], size, size).reshape(5, 2, 6)
            print(f'{height}m {screen}px {size:.2f}px min peak side/front (first 34 ms)',
                  bounds[:, :, :4].min(axis=(0, 2)).round(4))
            if previous:
                baseline = response(old, size, size)
                print('First tile old/new, strongest old tile', baseline[0].round(4),
                      bounds[:, :, 0].min().round(4), baseline.max().round(4))
            if bounds[:, :, :4].min() < .18:
                raise ValueError('Flash lost to filtering')
    streaks = response(tiles[60:63], 3, 8)
    dot = response(tiles[63:], 3, 3)
    print('Streaks at 3 x 8, end-on at 3 x 3', np.r_[streaks, dot].round(4))
    if min(streaks.min(), dot.min()) < .15:
        raise ValueError('Streak lost to filtering')


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
