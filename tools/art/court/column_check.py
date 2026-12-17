"""Read back the packed roof volume, measure wrap continuity, and check projected density."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import column_bake as bake


def unpack(sheet):
    # Independent UE-style slice lookup. Rows of 16 Z planes.
    volume = np.empty((192, 192, 256, 4), np.uint8)
    if sheet.shape != (3072, 3072, 4) or sheet.dtype != np.uint8:
        raise ValueError('Invalid column image')
    for i in range(256):
        v, u = (192*k for k in divmod(i, 16))
        volume[:, :, i] = sheet[v:v+192, u:u+192].transpose(1, 0, 2)
    return volume


def inspect(root):
    doc = json.loads((root/'column.json').read_bytes())
    file = root/bake.SHEET
    if (doc['file'] != file.name or doc['sha256'] != sha256(file.read_bytes()).hexdigest()
            or (doc['frame_xyz'], doc['count'], doc['frames_per_second'], doc['width_m'], doc['height_m'])
            != ([48, 48, 64], 64, 12, 18, 32)):
        raise ValueError('Unexpected volume')
    data = unpack(np.asarray(Image.open(file)))
    sides = []
    for i in range(64):
        x, y, z = i%4*48, i//4%4*48, i//16*64
        field = data[x:x+48, y:y+48, z:z+64]
        alpha = field[..., 3]
        if (alpha[[0, -1]].any() or alpha[:, [0, -1]].any() or alpha[:, :, [0, -1]].any()
                or alpha.max() < 190):
            raise ValueError(f'Empty or cut field at {i}')
        if (np.ptp(field[..., :3], axis=(0, 1, 2)) < 72).any():
            raise ValueError(f'Lost directional response at {i}')
        depth = np.square(alpha.astype('f')/255).sum(0)*(18/48)
        sides.append(1-np.exp2(-2.1*depth))
    sides = np.asarray(sides)
    delta = np.mean(np.abs(sides-np.roll(sides, 1, axis=0)), axis=(1, 2))
    if delta.min() < .001 or delta.max() > np.median(delta)*4:
        raise ValueError(f'Discontinuous frames {delta}')
    print('side alpha MAE min, median, max, seam', np.round(
        [delta.min(), np.median(delta), delta.max(), delta[0]], 5))
    for z in (0, 16, 32, 48):
        means = sides[:, :, z:z+16].mean((1, 2))
        print('side opacity at metres', z/2, 'to', (z+16)/2, 'min, mean, max',
              np.round([means.min(), means.mean(), means.max()], 3))


if __name__ == '__main__':
    inspect(Path(sys.argv[1]))
