"""Private fixture for the art kit. No battlefield map or project writes."""
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from muzzle_check import read
from muzzle_grade import VALE, PATCHES
from vale_landform import sample


def falloff(offset):
    v = np.clip(1.-np.abs(offset)*.5, 0., 1.)
    return v*v*(3.-2.*v)


def pack(terrain, big):
    """Independent reference for the adapter's interpolation and byte encoding."""
    mid = len(terrain)//2
    w = 14 if big else 7
    z = terrain[mid-w:mid+w+1, mid-w:mid+w+1]
    if not big:
        h = np.empty((29, 29))
        h[::2, ::2] = z
        h[::2, 1::2] = .5*(z[:, :-1]+z[:, 1:])
        h[1::2, ::2] = .5*(z[:-1]+z[1:])
        h[1::2, 1::2] = .5*(z[1:, :-1]+z[:-1, 1:])
        z = h
    low, high = z.min(), z.max()
    span = high-low
    raw = ((z-low)*255./span+.5).astype('u1') if span else np.zeros(z.shape, 'u1')
    return float((low+high)*.5), float(span), raw


def check(grade, folder):
    grid = np.frombuffer(read(grade, VALE), '<f4').reshape(2049, 2049, 2)[::2, ::2]
    pixels = np.zeros((1024, 2048), 'u1')
    coords = np.arange(-20, 21)*.25
    x, y = coords[None, :], coords[:, None]
    rows = []
    for index, (px, py) in enumerate(PATCHES):
        cx, cy = px|1, py|1
        base = sample(grid, (cx+x)*.5, (cy-y)*.5)
        if base[:, :, 1].min() < .9999:
            raise ValueError('Need full grade weight')
        grade_cm = 100.*(base[:, :, 0]-base[20, 20, 0])
        old = 100.*(sample(grid, (cx+.09)*.5, (cy+.06)*.5)[0]-base[20, 20, 0])-3.
        for case, depth in enumerate((30, 100, 100)):
            terrain = grade_cm-depth*falloff(x)*falloff(y)
            if case==2:
                terrain -= 100.*falloff(x-2.)*falloff(y)
            z, span, tile = pack(terrain, case!=0)
            slot = (0, 63, 64, 127, 128, 2047)[index] if case==0 else 190+index*2+case
            i, j = divmod(slot, 64)
            pixels[32*i:32*i+29, 32*j:32*j+29] = tile
            yaw = index*1.431
            data = [slot, 400 if case else 180, 9, -6, math.cos(yaw), math.sin(yaw),
                    index%2, span, 0., 1.05 if index%2 else .95]
            rows.append(dict(x=cx, y=cy, z=z, data=data, old=float(old), ground=terrain.ravel().tolist()))
    folder.mkdir(exist_ok=False)
    Image.fromarray(pixels).save(folder/'T_TestRim.png')
    (folder/'sites.json').write_text(json.dumps(rows), encoding='utf8')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
