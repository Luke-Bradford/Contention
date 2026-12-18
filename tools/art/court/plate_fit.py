"""Blender. Match the exterior paint corners on every loose panel before emitting a kit."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from door_fit import load, CM, DOORS
from wreck_door_fit import reopen
from wreck_records import PAIRS
from plate_geometry import SHAPES, check, corners, header, rotation, verify


def build(panels, ash, out):
    paths = (panels/'doors.json', ash/'wreck_doors.json')
    payloads = [p.read_bytes() for p in paths]
    digests = [(p.name, sha256(raw).hexdigest()) for p, raw in zip(paths, payloads)]
    doors, records = map(json.loads, payloads)
    if not out.is_dir() or any((out/name).exists() for name in ('plates.json', 'plate_sheets.h')):
        raise ValueError('Use a fresh output directory')
    high = 0.
    table = {}
    for unit in ('adc_ltv', 'edp_ltv'):
        source = np.array([doors['mounts'][unit+'_intact']['pins_cm'][k] for k in DOORS])
        shapes = {}
        for key in DOORS:
            for shape in SHAPES:
                tag = f'{unit}_{key}_{shape}'
                quad = corners(doors['files'], unit, key, shape)
                table['SM_'+tag] = quad.tolist()
                shapes[key, shape] = quad
                for lod in range(3):
                    name = f'{tag}_lod{lod}.fbx'
                    tri, _ = load(panels/name, doors['files'][name])
                    high = max(high, verify(quad, tri*CM, name))
        for state, _ in PAIRS.values():
            prefix = f'SM_{unit}_{state}_'
            faces = {}
            mounts = []
            for key in DOORS:
                for shape in SHAPES:
                    name = prefix+key+'_'+shape
                    row, tris = reopen(ash, records, name)
                    pin = np.asarray(row['mount_m'])*CM
                    if shape == 'whole':
                        mounts.append(pin)
                    check(np.allclose(pin, mounts[-1]), name)
                    faces[key, shape] = tris*CM
            rot = rotation(source, mounts)
            for (key, shape), tri in faces.items():
                name = prefix+key+'_'+shape
                q = shapes[key, shape]@rot
                high = max(high, verify(q, tri, name))
                table[name] = q.tolist()
    with (out/'plate_sheets.h').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(header(table, digests))
    with (out/'plates.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(table, stream, separators=(',', ':'))
    print(f'PASS 72 running LODs and 72 wreck panels, max vertex plane offset {high:.4f} cm', flush=True)


if __name__ == '__main__':
    panels, ash, out = (Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:])
    build(panels, ash, out)
