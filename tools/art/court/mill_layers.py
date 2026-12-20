"""Read the actual Vale gameplay footprints for the art study. No simulation writes."""
import hashlib
import json
from pathlib import Path
import numpy as np

from mill_site import LO, HI, elevations
from vale_plan import checks
from vale_map_digest import map_digests

DATA = Path(__file__).resolve().parents[3]/'data'
SURVEY = DATA/'maps/brodek_vale'
STEP = 2


def read(path):
    return json.loads(path.read_bytes())


def in_patch(x, y, margin=0):
    return LO-margin <= x <= HI+margin and LO-margin <= y <= HI+margin


def feature_cells(world):
    # map_checks already cuts out the gaps where roads and tracks meet line features.
    owners = {}
    for f, cells in checks.feature_cells(world):
        for i, j in sorted(cells):
            x, y = STEP*i+1, STEP*j+1
            if in_patch(x, y, 12):
                if (x, y) in owners:
                    if owners[x, y] != f['type']:
                        raise ValueError('Resolve mixed feature precedence for the new survey')
                    continue
                owners[x, y] = f['type']
                yield f, x, y


def tree_sites(world):
    for tree in world['trees']:
        x, y = tree['at']
        if in_patch(x, y, 18):
            height = tree.get('height_m')
            if type(height) not in (float, int) or not np.isfinite(height) or height <= 0:
                raise ValueError('Missing or invalid tree height on '+tree['id'])
            yield tree


def leaf_sites(world):
    """Planar centres and leaf scatter radii. Preserve the column count for an empty patch."""
    sites = [(t['at'][0], t['at'][1], t['height_m']*.26) for t in tree_sites(world)]
    return np.asarray(sites, dtype=float).reshape(-1, 3)


def shelter(world):
    feature, = [f for f in world['features'] if f['id']=='bus_stop' and f['type']=='shed']
    return tuple(np.mean(feature['polygon'], axis=0))


def check_mood():
    mood = read(SURVEY/'dressing.json')['mood']
    if (mood['season'], mood['sky'], mood['hdri']) != ('late_autumn', 'overcast', 'overcast_soil_puresky'):
        raise ValueError('Check the current season and sky against the Vale study')
    return mood


def corners():
    axis = np.arange(LO-1, HI+2, STEP)
    return np.meshgrid(axis, axis)


def survey_hash():
    return map_digests((SURVEY/'map.json').read_bytes())[0]


def save_grid(folder, views, h):
    z = elevations(h, *corners())
    record = dict(views=views, heights=z.round(4).tolist(), survey=survey_hash())
    (folder/'camera_grid.json').write_text(json.dumps(record, allow_nan=False), encoding='utf8')


# Mirrors ContentionVfx::SurfaceAt for the intact Vale map.
PROP_LOOK = dict(vehicle='hulk', shed='building', pile='wall', bales='field', fence='hedge')


def cells(world):
    """One record per cell, in the same south-to-north row order as the camera grid."""
    features = {(x, y): f for f, x, y in feature_cells(world)}
    trees = {}
    for tree in tree_sites(world):
        key = tuple(int(a//STEP)*STEP+1 for a in tree['at'])
        trees.setdefault(key, []).append(tree['id'])
    terrain = checks.terrain_lookup(world)
    result = []
    for y in range(LO, HI+1, STEP):
        for x in range(LO, HI+1, STEP):
            i, j = x//STEP, y//STEP
            f = features.get((x, y), {})
            result.append([i, j, terrain((i, j)), f.get('type'), f.get('id'), trees.get((x, y), [])])
    return result


def projected(matrix, heights):
    x, y = corners()
    z = np.asarray(heights, dtype=float)
    m = np.asarray(matrix, dtype=float)
    if z.shape != x.shape or m.shape != (4, 4) or not np.isfinite(m).all() or not np.isfinite(z).all():
        raise ValueError('Invalid view or corner grid')
    clip = np.stack([x, y, z, np.ones_like(z)], axis=-1) @ m.T
    w = clip[:, :, 3:4]
    xy = clip[:, :, :2]/np.maximum(w, .0001)
    xy = (xy*(1., -1.)+1.)*(960., 540.)

    def quads(points):
        return np.stack((points[:-1, :-1], points[:-1, 1:], points[1:, 1:], points[1:, :-1]),
                        axis=2).reshape(-1, 4, points.shape[-1])

    q = quads(xy)
    visible = ((quads(w) > 0).all(axis=(1, 2)) & (q.max(axis=1) >= 0).all(axis=1)
               & (q.min(axis=1) <= (1920, 1080)).all(axis=1))
    ids = np.flatnonzero(visible)
    if not len(ids):
        raise ValueError('The camera misses the entire patch')
    return np.column_stack((ids, q[ids].reshape(-1, 8).round())).astype(int).tolist()


def check_night(folder, shots):
    """The day overlay also serves the two static night frames at the same aspect ratio."""
    views = read(folder/'camera_grid.json')['views']
    for key, _, shot, _, _ in shots:
        if key == 'mill_house':
            continue
        for suffix in ('-lit', '-dark'):
            name = shot+suffix
            record = views[name]
            if (np.shape(record['matrix']) != (4, 4)
                    or not np.allclose(record['matrix'], views[shot]['matrix'], atol=.0001, rtol=0.)
                    or hashlib.sha256((folder/(name+'.png')).read_bytes()).hexdigest() != record['sha256']):
                raise ValueError('Night picture or camera changed '+name)


def inspect_data(folder, shots):
    grid = read(folder/'camera_grid.json')
    if grid['survey'] != survey_hash():
        raise ValueError('Survey changed since rendering')
    views = {}
    for key, _, shot, _, _ in shots:
        view = grid['views'][shot]
        if hashlib.sha256((folder/(shot+'.png')).read_bytes()).hexdigest() != view['sha256']:
            raise ValueError('Projection belongs to a different frame '+shot)
        views[key] = projected(view['matrix'], grid['heights'])
    rules = read(DATA/'combat_rules.json')
    features = {**rules['features'], **read(DATA/'props.json')['props']}
    surfaces = read(DATA/'vfx.json')['surfaces']
    looks = {k: surfaces[PROP_LOOK.get(k, k)]['look'] for k in [*features, *rules['terrain']]}
    return dict(views=views, cells=cells(read(SURVEY/'map.json')), features=features,
                terrain=rules['terrain'], peek=rules['los']['peek_cells'], looks=looks)
