"""Weather charts in local metres for the 45 intact Brodek Vale exteriors."""
from hashlib import sha256
import json

import numpy as np

SIZE = 512
GUTTER = 10
ROOF = {'Tile', 'ClayTile', 'Sheet', 'ProfileSheet', 'RoofSlate'}
WALL = {'RubbleStone', 'Stone', 'Render', 'LimeRender', 'FiredBrick', 'Brick',
        'TimberBoard', 'Ash', 'CastMineral', 'Binder', 'Dress'}
# Bottom-up pixel rectangles. Keep a separate projection for each aspect.
CHARTS = ((0, 256, 512, 256), (0, 0, 256, 128), (256, 0, 256, 128),
          (0, 128, 256, 128), (256, 128, 256, 128))


def digest(path):
    value = sha256()
    with path.open('rb') as handle:
        for data in iter(lambda: handle.read(1 << 20), b''):
            value.update(data)
    return value.hexdigest()


def survey(folder, pins):
    """Reject a different study before writing any new output."""
    for name, expected in pins.items():
        if digest(folder/name) != expected:
            raise ValueError('Study changed at '+name)
    wear = json.loads((folder/'wear.json').read_bytes())
    street = folder/'StreetPass'
    plan = (street/'maps/brodek_vale/map.json').read_bytes()
    models = json.loads((street/'layout.json').read_bytes())['models']
    plots = [f for f in json.loads(plan)['features'] if f['type'] == 'building']
    if (sha256(plan).hexdigest() != wear['map_sha256'] or len(plots) != 45 or
            len(models) != 45 or {p['id'] for p in plots} != models.keys() or
            models.keys() != wear['buildings'].keys()):
        raise ValueError('Expected the 45 fitted Vale plots')
    return [(p, models[p['id']]['source'], wear['buildings'][p['id']]) for p in plots]


def centroid(polygon):
    p = np.asarray(polygon, dtype=float)
    q = np.roll(p, -1, axis=0)
    a = p[:, 0]*q[:, 1]-p[:, 1]*q[:, 0]
    if not np.isfinite(p).all() or abs(a.sum()) < .001:
        raise ValueError('Invalid wall polygon')
    return ((p+q)*a[:, None]).sum(axis=0)/(3*a.sum())


def charts(points, normals, roofs, bounds):
    """One plane per face so no triangle interpolates between atlas cells."""
    lo, hi = np.array(bounds)
    if (not np.isfinite(points).all() or not np.isfinite(normals).all()
            or not np.all(hi > lo)):
        raise ValueError('Invalid projection geometry')
    p = np.clip((points-lo)/(hi-lo), 0, 1)
    x, y = normals[:, 0], normals[:, 1]
    side = np.abs(x) > np.abs(y)
    cell = np.where(roofs, 0, np.where(side, 3+(x > 0), 1+(y > 0)))
    x0, y0, w, h = np.asarray(CHARTS)[cell].T
    u = np.where(side & ~roofs, p[:, 1], p[:, 0])
    v = np.where(roofs, p[:, 1], p[:, 2])
    return np.column_stack((x0+GUTTER+u*(w-2*GUTTER), y0+GUTTER+v*(h-2*GUTTER)))/SIZE


def spill(record):
    """Only mark an actual fitted break. A house can lack either eave."""
    axis = record['axis']
    for first, second in zip(record['gutters'], record['gutters'][1:]):
        a, b = np.array(first[-1]), np.array(second[0])
        if (record['gap_m'] > 0 and abs(a[1-axis]-b[1-axis]) < .15
                and abs(b[axis]-a[axis]-record['gap_m']) < .001):
            return a, b
    return None


def noise(rng, x, y):
    """Smooth value noise in metres, independent of chart resolution."""
    values = rng.random((256, 256))
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x-i, y-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    def row(k):
        return values[k % 256, i % 256]*(1-u)+values[k % 256, (i+1) % 256]*u
    return row(j)*(1-v)+row(j+1)*v


def roof(rng, x, y, record, sheet):
    """Clouds of lichen, repairs following courses and damp on the lower slope."""
    a = record['axis']
    u, v = (x, y) if a == 0 else (y, x)
    lo, hi = np.array(record['bounds_m'])[:, 1-a]
    slope = (v-lo)/(hi-lo)
    edge = abs(slope-.5)*2
    bloom = noise(rng, u*.49, v*.66)
    grain = noise(rng, u*3, v*4)
    patch = noise(rng, u*.3, v*.44)
    # Align the repairs to the sheet width or to staggered courses of pantiles.
    j = np.floor(v/.29)
    i = np.floor(u/(.82 if sheet else .216)+(0 if sheet else .5*(j % 2)))
    tone = noise(rng, i, np.zeros_like(j) if sheet else j)
    replace = (noise(rng, np.floor(i/(2 if sheet else 6)), np.floor(j/5)) > .87)
    damp = (.25+.75*slope)*np.clip((.69-bloom)*2+.28*edge, 0, 1)
    moss = np.clip((.53-.56*bloom-.48*grain+.16*edge)*3.8, 0, 1)*slope
    tint = np.array([.51, .33, .23]) if sheet else np.array([.51, .24, .43])
    light = .61+.38*patch+.26*(grain-.5)+.47*(tone-.5)-.26*damp
    return light[..., None]-moss[..., None]*tint*.64+replace[..., None]*[.36, .25, .19]


def wall(rng, u, z, cell, record):
    """Wind-driven wash, broken lime, mud splash and the two ends of a torn gutter."""
    columns = noise(rng, u*4.5, z*.24)
    broad = noise(rng, u*.48, z*.38)
    flake = noise(rng, u*8, z*9)
    shaded = cell in (2, 3)
    foot = np.clip(1-z/(.55+1.15*broad+.5*columns), 0, 1)
    runs = np.clip((columns-.53)*2.7, 0, 1)*(.22+.78*broad)
    wash = .76+.32*broad+.12*(flake-.5)-.32*runs
    chips = np.clip((.73-flake-.68*broad)*3, 0, 1)*foot
    wet = .52*foot+.13*shaded*runs
    gap = spill(record)
    if gap is not None and cell == 2+2*record['axis']:
        for end in gap:
            distance = u-end[record['axis']]-.055*(columns-.5)
            below = end[2]-z
            wet += (below >= 0)*np.exp(-np.maximum(0, below)*.17)*(
                .61*np.exp(-(distance/.157)**2)+.22*np.exp(-(distance/.63)**2))
    return (wash[..., None]-wet[..., None]*[.72, .65, .56]
            -chips[..., None]*[.09, .23, .26])


def atlas(key, record, sheet):
    seed = sha256((key+'/'+str(record['phase'])).encode()).digest()[:8]
    rng = np.random.default_rng(int.from_bytes(seed, 'big'))
    lo, hi = np.array(record['bounds_m'])
    out = np.empty((SIZE, SIZE, 3), dtype=np.uint8)
    for cell, (left, bottom, w, h) in enumerate(CHARTS):
        axes = [0, 1] if not cell else [int(cell >= 3), 2]
        def coords(length, axis):
            t = np.clip((np.arange(length)+.5-GUTTER)/(length-2*GUTTER), 0, 1)
            return lo[axis]+(hi[axis]-lo[axis])*t
        x, y = np.meshgrid(coords(w, axes[0]), coords(h, axes[1]))
        rgb = roof(rng, x, y, record, sheet) if not cell else wall(rng, x, y, cell, record)
        gain = 1+record['wash']*(rgb-1)
        out[bottom:bottom+h, left:left+w] = np.rint(170*np.clip(gain, .16, 1.5))
    return out
