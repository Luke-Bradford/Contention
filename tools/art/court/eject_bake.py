"""Vale street impacts. Convert the two Grit density fields and choose actual landing points."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from column_bake import visibility
from eject import AGES
from grit_field import unpack
from grit_layout import CUES, DZ, HEIGHT, N, SPAN, TILE, WIDTH
from grit_spray import spray
from mg_output import release
from muzzle_bake import atlas, block
from street_timing import FPS

SHAPE = (WIDTH, WIDTH, HEIGHT)
CHUNKS = 160


def paths(rows):
    """Recover flight time from a sample near each apex and the original landing time."""
    ids = np.argsort(-rows[0, :, 0], kind='stable')[:CHUNKS]
    radius, _, end = rows[0, ids].T
    z = rows[1:, ids, 2]
    peak = np.argmax(z, axis=0)+1
    remaining = (end-peak)/FPS
    if np.any(remaining <= 0) or np.any(z.max(axis=0) <= 0):
        raise ValueError('Missing apex')
    duration = remaining+2*z.max(axis=0)/(9.81*remaining)
    last = np.ceil(end).astype(int)-1
    xy = rows[last, ids, :2]
    start = end/FPS-duration
    if (not np.isfinite(rows).all() or start.min() < 0 or np.any(abs(xy) >= SPAN/2)
            or np.any(duration <= 0) or np.any(end/FPS+.18 >= (N-1)/FPS)):
        raise ValueError('Flight outside clip')
    return np.column_stack((xy, radius, start, duration))


def light(tile):
    # Grit measures vertical optical depth. UE needs X,Y,Z with Y reversed.
    depth = unpack(tile).transpose(2, 1, 0)[:, ::-1, :]
    opacity = np.clip(depth/4., 0, 1)
    # Estimate light from above and each side. Optical distance per voxel is
    # different vertically and horizontally. Keep dust on the ground plane.
    d = depth*(SPAN/WIDTH)/DZ
    x0, x1 = visibility(d, 0), visibility(d, 0, True)
    y0, y1 = visibility(d, 1), visibility(d, 1, True)
    sky = visibility(depth, 2, True)
    rgb = (sky*.52+(x0+x1+y0+y1)*.12, .5+.5*(x1-x0), .5+.5*(y1-y0))
    rgba = np.stack((*rgb, np.sqrt(opacity)), axis=-1)
    return np.uint8(np.rint(255*np.clip(rgba, 0, 1)))


def bake(source, out):
    from PIL import Image
    manifest = json.loads(Path(__file__).with_name('grit_kit.json').read_bytes())
    for row in manifest['assets']:
        for name, digest in row['sha256'].items():
            if sha256((source/name).read_bytes()).hexdigest() != digest:
                raise ValueError(name)
    with release(out) as dest:
        for cue in CUES:
            field = np.empty((4*WIDTH, 4*WIDTH, HEIGHT*(len(AGES)//16), 4), 'u1')
            data = np.asarray(Image.open(source/(cue+'.png')))
            for i, age in enumerate(AGES):
                y, x = divmod(age, 8)
                tile = data[y*TILE:(y+1)*TILE, x*TILE:(x+1)*TILE]
                field[block(i, SHAPE)] = light(tile)
            Image.fromarray(atlas(field)).save(dest/('T_'+cue+'.png'))
            (dest/('T_'+cue+'Bed.png')).write_bytes((source/(cue+'_fallout.png')).read_bytes())
            (dest/(cue+'.json')).write_text(json.dumps(paths(spray(cue)).tolist()), encoding='utf8')


if __name__ == '__main__':
    bake(Path(sys.argv[1]), Path(sys.argv[2]))
