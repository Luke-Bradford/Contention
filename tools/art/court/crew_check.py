"""Validate private crew assets without loading Unreal or Blender."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crew_rules import geometry, inspect, MODELS


def projection(points, height, heading):
    """Pixels from image centre with the game camera aimed at the ground pivot at 1920x1080."""
    pitch = np.deg2rad(np.interp(np.log(height), np.log([12, 90, 1500]), [28, 50, 82]))
    a = np.deg2rad(heading)
    x, y, z = points.T
    d = x*np.cos(a)+y*np.sin(a)
    f = 960/np.tan(np.deg2rad(25))
    scale = f/(height/np.sin(pitch)+d*np.cos(pitch)-z*np.sin(pitch))
    return np.column_stack(((y*np.cos(a)-x*np.sin(a))*scale, (d*np.sin(pitch)+z*np.cos(pitch))*scale))


def checked(path, pin):
    content = path.read_bytes()
    if sha256(content).hexdigest() != pin:
        raise ValueError(f'SHA-256 mismatch for {path}')
    return content


def verify(root, r15):
    pins = json.loads(Path(__file__).with_name('crew_kit.json').read_bytes())
    doc = json.loads(checked(root/'Props/manifest.json', pins['props']))
    empty = json.loads(checked(root/'Backs/empty.json', pins['backs']))
    for name, pin in doc['textures'].items():
        checked(r15/'textures'/name, pin)
    if [(r['faction'], r['level']) for r in empty] != [(f, i) for f in ('adc', 'edp') for i in range(3)]:
        raise ValueError('Empty pack roster')
    for r in empty:
        checked(root/'Backs'/r['file'], r['sha256'])
        checked(r15/r['original'], r['original_sha256'])
    if len(doc['models']) != len(MODELS):
        raise ValueError('Wrong number of models')
    report = {}
    for item, ident in zip(doc['models'], MODELS):
        if tuple(item[k] for k in ('faction', 'family', 'state', 'pivot')) != ident:
            raise ValueError(f'Expected crew model {ident}')
        faction, kind, state, _ = ident
        if [r['level'] for r in item['lods']] != [0, 1, 2]:
            raise ValueError('LOD count')
        positions = []
        for row in item['lods']:
            file = root/'Props'/row['file']
            payload = checked(file, row['sha256'])
            facts = inspect(payload, state, kind, row['level'], row['attach_m'])
            if any(row[k] != facts[k] for k in facts) or row['attach_m'] != item['lods'][0]['attach_m']:
                raise ValueError(f'Geometry or attachment mismatch for {file}')
            positions.append(geometry(payload)[0])
        if state == 'deployed':
            for height in (40, 150):
                sizes, delta = [], []
                for angle in range(0, 360, 15):
                    frames = [projection(p, height, angle) for p in positions]
                    edges = np.array([[p.min(0), p.max(0)] for p in frames])
                    sizes.append(edges[-1, 1]-edges[-1, 0])
                    delta.append(np.ptp(edges, 0).max())
                report[f'{faction}_{kind}_{height}'] = dict(
                    min_width_height_px=np.min(sizes, 0).round(2).tolist(),
                    worst_lod_edge_px=round(float(max(delta)), 3))
    return report


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
