"""Compare the packed dust fields before UE block compression, in muzzle space."""
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from muzzle_bake import DUST, DX, age, block, grid
from muzzle_check import check, read, unpack


def profile(frame):
    """Return centre heights, unevenness across the forward arc and overhead opacity."""
    if frame.shape != DUST+(4,) or frame.dtype != np.uint8:
        raise ValueError('Expected a single RGBA8 Lift field')
    x, y, z = grid(DUST)
    x, y, z = x-9., y-12., z-DX
    density = (frame[..., 3].astype(float)/255.)**2

    def centre(mask):
        part = density*mask
        if part.sum() == 0:
            raise ValueError('Empty dust sector')
        return (part*z).sum()/part.sum()

    head = centre(x > abs(y))
    flank = centre(abs(y) > abs(x))
    opacity = 1.-np.exp(-2.4*DX*density.sum(axis=2, keepdims=True))
    # Equal five-degree sectors, -90 to +90 degrees from the barrel.
    angle = np.arctan2(y, x)
    sectors = np.histogram(angle, 36, (-np.pi/2, np.pi/2), weights=opacity)[0]
    return head, flank, sectors.std()/sectors.mean(), opacity.sum()*DX**2, opacity.max()


def report(folder, manifest):
    pins = json.loads(Path(__file__).with_name(manifest).read_bytes())['sha256']
    for name in ('bore.json', 'T_Jet.png', 'T_Bed.png'):
        read(folder/name, pins[name])
    raw = read(folder/'T_Lift.png', pins['T_Lift.png'])
    check(folder)
    with Image.open(BytesIO(raw)) as image:
        volume = unpack(np.asarray(image), DUST)
    print(manifest, 'time s, nose m, side m, forward CV, area m2, peak opacity')
    for i in (16, 20, 25, 32, 39, 48):
        print(*np.round([age(i, True), *profile(volume[block(i, DUST)])], 3))


if __name__ == '__main__':
    report(Path(sys.argv[1]), 'muzzle_release.json')
    report(Path(sys.argv[2]), 'front_release.json')
