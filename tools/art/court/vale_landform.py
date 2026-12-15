"""Brodek Vale presentation heights. Map metres, rows run south to north."""
import hashlib
import json
from tempfile import NamedTemporaryFile
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from vale_plan import MAP, OUT

STEP = .5
SIZE = 1024


def ramp(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def distance(x, y, line, signed=False):
    """Negative inside closed banks. Vertex distance beyond the end of a segment."""
    d = np.full(np.broadcast_shapes(x.shape, y.shape), np.inf, np.float32)
    inside = np.zeros_like(d, bool)
    for (a, b), (u, v) in zip(line, line[1:]):
        dx, dy = u-a, v-b
        if dx == 0 and dy == 0:
            continue
        t = np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy), 0, 1)
        d = np.minimum(d, (x-a-t*dx)**2+(y-b-t*dy)**2)
        if signed and dy:
            inside ^= ((b > y) != (v > y)) & (x < a+dx*(y-b)/dy)
    return np.where(inside, -1, 1).astype('f')*np.sqrt(d)


def survey(x, y, ridges):
    z = np.zeros(np.broadcast_shapes(x.shape, y.shape), 'f')
    for r in ridges:
        d = distance(x, y, r['crest'])
        z = np.maximum(z, r['height_m']*(1-(d/r['half_width_m'])**2))
    return z


def bell(x, width):
    return np.exp(-(x/width)**2)


def sculpt(x, y, world):
    """Absolute proposed bed and blend weight. Protect existing surveyed joins."""
    routes = {t['id']: t['line'] for t in world['terrain'] if 'line' in t}
    pond = next(t['polygon'] for t in world['terrain'] if t['id'] == 'mill_pond')
    base = survey(x, y, world['relief'])
    # Two spurs break above the head of the meadow. A branching hollow collects
    # runoff between them and broadens downslope towards the old mill pond.
    stream = y-504-14*np.sin((x-475)/37)-.21*(x-682)
    spur = x + 19*np.sin(y/62) + 5*np.sin(y/19)
    folds = (2.3*bell(spur-373, 45)*bell(y-418, 144)
             - 1.9*bell(spur-288, 34)*bell(y-392, 173)
             + 2.7*bell(stream+59, 33)*bell(x-631, 91)
             + 1.7*bell(stream-48, 28)*bell(x-623, 89)
             - 2.1*bell(stream, 21)*bell(x-631, 72)
             + 1.45*np.sin(spur/39+y/52)*np.sin(y/64)
             + .37*np.sin(spur/13-y/21)*np.cos(y/18))
    # Dampen the hard intersection of the parabolic survey ridges.
    z = .5 * base
    for u, v in ((8, 0), (-8, 0), (0, 8), (0, -8)):
        z += .125*survey(x+u, y+v, world['relief'])
    z += folds
    # Unequal shoulders with a ditch below the outer lip. Ease out the banks
    # where another lane or farm drive crosses, preserving its running surface.
    lanes = [distance(x, y, routes[name]) for name in ('west_lane', 'mill_lane', 'east_lane')]
    d = np.minimum.reduce(lanes)
    cross = np.partition(np.stack(lanes), 1, axis=0)[1]
    for name, line in routes.items():
        if name != 'main_road' and not name.endswith('_lane'):
            cross = np.minimum(cross, distance(x, y, line))
    bend = np.sin(.16*x+.19*y+.38*np.cos(.51*y))
    bank = d-5.8-.47*bend
    cut = (.72+.24*np.sin(.046*x+.034*y))
    z -= cut*(1-ramp(1.9, 5.4, d))
    z += ramp(2, 6, cross)*((.69+.25*bend)*bell(bank, 2.28)
                             - .53*bell(d-3.27-.17*bend, .71))
    # The water surface is a separate level plane. Warp the toe of the bank
    # independently of the broad grade, retaining the original inlet and neck.
    shore = distance(x, y, pond+pond[:1], True)
    shore += (.78*np.sin(x*.45+y*.37)+.54*np.sin(.16*x-.75*y)+.26*np.cos(x*1.7+y))
    shelf = (.38+.11*bend)*ramp(0, 3.4, shore) + .028*np.maximum(0, shore)
    shelf += (.56+.38*np.sin(y/6+x/13))*bell(shore-6, 2.9)*ramp(0, 4, shore)
    shelf -= 1.65*ramp(0, -7, shore)
    z = shelf + ramp(9, 45, shore)*(np.maximum(z, .45)-shelf)
    weight = ramp(8, 23, distance(x, y, routes['main_road']))
    for rec in world['features']:
        if 'polygon' not in rec:
            continue
        xs, ys = zip(*rec['polygon'])
        dx = np.maximum(0, np.maximum(min(xs)-x, x-max(xs)))
        dy = np.maximum(0, np.maximum(min(ys)-y, y-max(ys)))
        weight = np.minimum(weight, ramp(2, 16, np.hypot(dx, dy)))
    # Keep the church walk, graveyard, and fixed street assembly at their old grade.
    weight = np.minimum(weight, ramp(0, 14, np.maximum(abs(x-470)-43, abs(y-533)-26)))
    rim = np.minimum(np.minimum(x, y), SIZE-np.maximum(x, y))
    return z, weight*ramp(0, 28, rim)


def bake(world):
    if world['id'] != 'brodek_vale' or world['size_m'] != SIZE:
        raise ValueError('Expected the Brodek Vale survey')
    axis = np.arange(0, SIZE+STEP, STEP, dtype='f')
    result = np.empty((len(axis), len(axis), 2), '<f4')
    for i in range(0, len(axis), 128):
        z, w = sculpt(axis[None, :], axis[i:i+128, None], world)
        result[i:i+128] = np.stack((z, w), -1)
    if not np.isfinite(result).all():
        raise ValueError('Non-finite grade')
    return result


def sample(grid, x, y):
    """Sample the same SW to NE triangles as the terrain renderer."""
    a, b = [np.asarray(np.clip(v/STEP, 0, len(grid)-1)) for v in (x, y)]
    i, j = [np.minimum(v.astype('i'), len(grid)-2) for v in (a, b)]
    s, t = (a-i)[..., None], (b-j)[..., None]
    return (grid[j, i]*(1-np.maximum(s, t)) + grid[j+1, i+1]*np.minimum(s, t)
            + grid[j, i+1]*np.maximum(s-t, 0) + grid[j+1, i]*np.maximum(t-s, 0))


def export(folder, source):
    plan = source.read_bytes()
    data = bake(json.loads(plan))
    folder.mkdir(parents=True, exist_ok=True)
    raw = data.tobytes()
    digest = hashlib.sha256(raw).hexdigest()
    record = dict(map_sha256=hashlib.sha256(plan).hexdigest(),
                  file='grade.rg32f', sha256=digest, side=len(data), spacing_m=STEP,
                  origin_m=[0, 0], rows='+Y', columns='+X', water_m=0,
                  channels=['target_m', 'weight'])
    publish(folder, record, raw)
    return record


def publish(folder, record, raw):
    # A reader sees the complete old or new pair, even on an interrupted bake.
    with NamedTemporaryFile(dir=folder, delete=False) as handle:
        temp = Path(handle.name)
    try:
        with ZipFile(temp, 'w') as bundle:
            bundle.writestr(record['file'], raw)
            bundle.writestr('grade.json', json.dumps(record, indent=2)+'\n')
        temp.replace(folder/'grade.zip')
    finally:
        temp.unlink(missing_ok=True)


if __name__ == '__main__':
    print(export(OUT/'Organic', MAP/'map.json'))
