"""Per-plot silhouettes for the Brodek Vale Homes families. Local metres."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MAP = HERE.parents[2]/'data/maps/brodek_vale/map.json'
INTACT = '8b3dd2f8870d9970f7681c99297d850da73c344f1d4552e7a0ed3b984e6bb634'

# Rise multiplier above the eave, eave projection factor, chimney travel
# along the ridge, open lean-to depth and width. Keep the door faces clear.
COTTAGES = {
    'west_0': (1.08, .82, .25, 0, 0),
    'west_4': (.87, 1.15, 3.1, 1.48, 3.1),
    'west_8': (1.14, 1.07, -.68, 0, 0),
    'north_fold_home': (.95, .94, 2.34, 1.65, 2.4),
}
BARNS = {
    'west_1_store': (1.07, .85, 0, 1.8, 4.6),
    'west_2_store': (.79, 1.17, 0, 0, 0),
    'west_6_store': (.91, .92, 0, 1.64, 3.4),
    'east_1_store': (1.16, .96, 0, 0, 0),
    'east_5_store': (.84, 1.22, 0, 1.86, 4.1),
    'east_7_store': (.97, .79, 0, 0, 0),
    'dairy_shed': (1.12, 1.10, 0, 0, 0),
    'mill_shed': (.74, .91, 0, 1.56, 4.7),
    'south_fold_stable': (1.02, 1.24, 0, 1.95, 3.6),
}
PROFILES = {**COTTAGES, **BARNS}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def survey():
    world = json.loads(MAP.read_bytes())
    rows = {r['id']: r for r in world['features'] if r['type'] == 'building'}
    result = {}
    for key in PROFILES:
        house = key in COTTAGES
        polygon = np.asarray(rows[key]['polygon'])
        dims = [9, 7] if house else [12, 8]
        if (polygon.shape != (4, 2) or not np.array_equal(np.ptp(polygon, axis=0), dims)
                or rows[key]['kind'] != ('house' if house else 'barn')):
            raise ValueError('Check Vale plot '+key)
        result[key] = dict(source='village_cottage' if house else 'village_barn',
                           centre_m=polygon.mean(0).tolist(), footprint_m=dims)
    return result


def reshape(points, key):
    """Bend in place. Use the final eave height for the overhang blend."""
    house = key in COTTAGES
    rise, projection, _, _, _ = PROFILES[key]
    x, y, z = points.T
    eave = 2.96 if house else 3.45
    z += np.maximum(0, z-eave)*(rise-1)
    # Keep posts, doors and masonry fixed below the eaves.
    y += np.sign(y)*np.maximum(0, abs(y)-(3.5 if house else 4.0))*(
        projection-1)*np.clip(z-eave+1, 0, 1)
    return points


def shelter(key):
    """An open timber bay against the service gable. Units in local XYZ."""
    _, _, _, depth, width = PROFILES[key]
    if not depth:
        return
    house = key in COTTAGES
    sign = -1 if house else 1
    wall = 4.5 if house else 6.
    z = 2.77 if house else 3.05
    half = width*.5

    def board(material, a, b, y1, y2, low, high, slope=0.):
        return material, [(sign*(wall+u), y, h-u*slope)
                          for h in (low, high) for u, y in ((a,y1),(b,y1),(b,y2),(a,y2))]

    pitch = .32
    for side in (-1, 1):
        y = side*(half-.18)
        yield board('Ash', depth-.26, depth-.12, y-.069, y+.069, 0, z-.12-(depth-.26)*pitch)
        yield board('Ash', -.06, depth-.04, y-.05, y+.05, z-.14, z, pitch)
    yield board('Ash', depth-.25, depth-.13, -half+.04, half-.04,
                z-depth*pitch-.22, z-depth*pitch-.04)
    yield board('Sheet', -.07, depth, -half, half, z, z+.038, pitch)
    for y in np.linspace(-half+.04, half-.04, int(width/.18)+1):
        yield board('Sheet', -.07, depth, y-.013, y+.013, z+.037, z+.062, pitch)
