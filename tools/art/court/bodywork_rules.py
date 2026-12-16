"""Presentation only. The frame numbers describe one staged, stationary take."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from math import isfinite
from random import Random

FPS = 24
END = 120
HIT = dict(glass=17, mirror=18, arch=34, door=50)
SEAMS = {'door': range(17, 329), 'mirror': range(529, 625), 'arch': range(4346, 4470)}


def partition(rows):
    groups = defaultdict(set)
    for i, (indices, slot) in enumerate(rows):
        names = {next((k for k, seam in SEAMS.items() if v in seam), 'frame') for v in indices}
        if len(names) != 1:
            raise ValueError(f'Face {i} bridges two moving parts')
        name, = names
        groups['glass' if name == 'door' and slot == 4 else name].add(i)
    if set(groups) != {'door', 'mirror', 'glass', 'arch', 'frame'} or groups['glass'] != {20}:
        raise ValueError('Cab partition incomplete')
    return groups


def split_pane(polygon):
    """Clip Voronoi cells against a convex side pane in XZ, retaining Y at intersections."""
    rng = Random(916)
    sites = [(x*.135-.27+rng.uniform(-.05, .05), z*.115-.172+rng.uniform(-.044, .044))
             for x in range(5) for z in range(4)]
    for x, z in sites:
        ring = list(polygon)
        for u, v in sites:
            if (x, z) == (u, v):
                continue
            cell = []
            a = ring[-1]
            dx, dz = u-x, v-z
            mid = (x+u)*dx/2+(z+v)*dz/2
            da = a[0]*dx+a[2]*dz-mid
            for b in ring:
                db = b[0]*dx+b[2]*dz-mid
                if (da < 0) != (db < 0):
                    cell.append(tuple(s+(t-s)*da/(da-db) for s, t in zip(a, b)))
                if db < 0:
                    cell.append(b)
                a, da = b, db
            if not cell:
                break
            ring = cell
        else:
            if len(ring) >= 3:
                yield ring


def check(tracks):
    """Validate baked poses in the export frame, metres and XYZW quaternions."""
    if set(tracks) != {'mirror', 'arch', 'door'}:
        raise ValueError('Incomplete motion')
    for key in ('mirror', 'arch', 'door'):
        rows = tracks[key]
        if len(rows) != END:
            raise ValueError('Missing frames '+key)
        for i, row in enumerate(rows):
            if len(row) != 7 or not all(isfinite(x) for x in row):
                raise ValueError('Invalid transform '+key)
            if abs(sum(x*x for x in row[3:])-1) > .0001:
                raise ValueError('Invalid rotation '+key)
            if i < HIT[key] and max(abs(x-y) for x, y in zip(row, rows[0])) > .0001:
                raise ValueError('Part moved before release '+key)
        if rows[-1][2] >= rows[0][2]-.5 or rows[-1][0] >= rows[0][0]-.4:
            raise ValueError('Part still on truck '+key)
        if max(abs(x-y) for x, y in zip(rows[-1], rows[-5])) > .01:
            raise ValueError('Part has not settled '+key)


def validate(root):
    """Check the release against its tracked index before an engine handoff."""
    manifest = json.loads(Path(__file__).with_name('bodywork.json').read_bytes())
    if manifest != json.loads((root/'bodywork.json').read_bytes()):
        raise ValueError('Wrong kit revision')
    data = (root/'motion.json').read_bytes()
    if sha256(data).hexdigest() != manifest['motion_sha256']:
        raise ValueError('Changed motion')
    motion = json.loads(data)
    if motion['fps'] != FPS or motion['first_frame'] != 1 or manifest['study_frames'] != HIT:
        raise ValueError('Changed timeline')
    check(motion['poses'])
    for key, part in manifest['parts'].items():
        stem = root/part['mesh']
        record = json.loads(stem.with_suffix('.json').read_bytes())
        if (record['name'] != part['mesh'] or record['unit'] != manifest['unit'] or record['part'] != key
                or any(record[k] != part[k] for k in ('triangles', 'sha256', 'slots'))
                or sha256(stem.with_suffix('.fbx').read_bytes()).hexdigest() != part['sha256']):
            raise ValueError('Wrong mesh or metadata '+key)
        if key in motion['poses'] and part['bind'] != motion['poses'][key][0]:
            raise ValueError('Bind mismatch '+key)


if __name__ == '__main__':
    import sys
    validate(Path(sys.argv[1]))
