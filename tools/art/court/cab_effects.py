"""Pack a small road stain and named visual anchors for the damaged cab only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from cab_fire import FINISH, IGNITE, REACH_ROAD, ROAD
from combat_atlas import bilinear, png, smooth


SPAN = 3.5
LAMPS = ((2.87, -.71, 2.38), (2.59, -1.39, 2.36), (ROAD[0], ROAD[1], .31))
SIZE = 512


def to_local(pos):
    return [pos[1], -pos[0], pos[2]]


def stain():
    """UV axes point along the inspection truck's X,Y. Keep a clean transparent margin."""
    rows, cols = np.indices((SIZE, SIZE), dtype='f')
    x = (cols+.5)/SIZE-.5
    y = .5-(rows+.5)/SIZE
    rng = np.random.default_rng(916)
    noise = np.zeros_like(x)
    for n, scale in ((6, .098), (16, .038), (38, .021), (115, .009), (250, .006)):
        grid = rng.uniform(-1., 1., (n+1, n+1)).astype('f')
        noise += bilinear(grid, (x+.5)*n, (y+.5)*n)*scale
    a, b = .85*x+.53*y, -.53*x+.85*y
    distance = np.hypot(a*.85, b*1.56)+noise
    wet = 1.-smooth(.145, .162, distance)
    rim = 1.-smooth(.119, .23, distance)
    for _ in range(70):
        u, v = rng.uniform(-.32, .32), rng.uniform(-.187, .187)
        radius = rng.uniform(.002, .022)
        drop = np.hypot(a-u, b-v)
        wet = np.maximum(wet, 1.-smooth(radius*.64, radius, drop))
    soot = (1.-smooth(.15, .39, distance))*(.53+.38*rng.random(x.shape))
    edge = 1.-smooth(.415, .477, np.maximum(abs(x), abs(y)))
    # Straight, linear masks, including total opacity for the feathered boundary.
    rgb = np.stack((wet, soot, rim), axis=-1)
    out = np.dstack((rgb*edge[..., None], rgb.max(axis=2)*edge))
    return np.rint(255*out).clip(0, 255).astype('uint8')


def export(dest):
    dest.mkdir(parents=True, exist_ok=False)
    path = dest/'T_cab_road.png'
    png(path, stain())
    kit = json.loads(Path(__file__).with_name('bodywork.json').read_bytes())
    rec = dict(unit=kit['unit'], body_sha256=kit['parts']['crushed']['sha256'],
               presentation_only=True, front='-Y', units='metres',
               lights_m={k: to_local(p) for k, p in zip(('inside', 'opening', 'road'), LAMPS, strict=True)},
               decal=dict(file=path.name, sha256=sha256(path.read_bytes()).hexdigest(),
                          size_m=SPAN, centre_m=to_local((*ROAD[:2], 0.)),
                          right=[0, -1, 0], up=[1, 0, 0], srgb=False,
                          rgba=['wet', 'soot', 'burnt_edge', 'union']),
               study_frames=dict(ignition=IGNITE, road_glow=REACH_ROAD, last=FINISH))
    (dest/'cab_fire.json').write_text(json.dumps(rec, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    export(Path(sys.argv[1]))
