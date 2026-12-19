"""Blender 5.3. One-piece driving hulls matching the split kit with four whole doors."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from door_export import CM, DOORS, assemble, hinge, load_body, panels, vehicle_states, write
from door_fit import load
from door_geometry import check_assembly


PIN = '93e576b0f6e8138ab734a80a91458d58f1f271e0c4b691e0190581a2093eed2c'
UNITS = ('adc_ltv', 'edp_ltv')


def check_mesh(unit, state, lod, path, kit, doors):
    """Reopen both deliveries. Retain each triangle, its winding and the wheel data."""
    def piece(stem):
        name = f'{unit}_{stem}_lod{lod}.fbx'
        return load(kit/name, doors['files'][name])

    hull, spin = load(path)
    carrier, original = piece(state+'_carrier')
    mount = doors['mounts'][unit+'_'+state]
    turn = np.array(mount['rotation'])
    whole = []
    for key in DOORS:
        panel, _ = piece(key+'_whole')
        placed = (panel*CM) @ turn.T+mount['pins_cm'][key]
        whole.append(placed/CM)
    return check_assembly(hull, carrier, np.concatenate(whole), spin, original)


def export(unit, lod, inputs, work):
    # Only the intact cabin has the complete door geometry. Fit all four
    # including inner trim before applying either pose.
    source, row = inputs[unit, 'intact', lod]
    _, _, _, faces, _, cuts = load_body(source, row)
    closed = []
    for key in DOORS:
        door = panels(faces, cuts[key], row, key, lod)['whole']
        door[:, :, :3] += hinge(key)
        closed.append(door)
    for state in ('intact', 'damaged'):
        source, row = inputs[unit, state, lod]
        meshes, body, mat, faces, keep, _ = load_body(source, row)
        cabin = np.concatenate([faces[keep], *closed])
        name = f'{unit}_closed_{state}_lod{lod}.fbx'
        yield state, name, write(assemble(meshes, body, cabin, mat), work/name)


def run(handover, kit, target):
    if target.exists():
        raise FileExistsError(target)
    raw = (kit/'doors.json').read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('Expected Body916/Panels/doors.json')
    doors = json.loads(raw)
    rows = json.loads((HERE/'door_faces.json').read_bytes())
    inputs = {}
    for job in vehicle_states.jobs(json.loads((handover/'manifest.json').read_bytes())):
        unit, state = job['unit'], job['state']
        if unit not in UNITS or state not in ('intact', 'damaged'):
            continue
        lod = int(job['lod'])
        row = rows.pop(f'{unit}_{state}_lod{lod}')
        source = (handover/job['source']).resolve()
        if not source.is_relative_to(handover) or sha256(source.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError(f'Changed input for {unit} {state} LOD{lod}')
        inputs[unit, state, lod] = source, row
    if rows or len(inputs) != 12:
        raise ValueError('Incomplete LTV source set')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        work = Path(temp)/'delivery'
        files = {}
        for unit in UNITS:
            for lod in range(3):
                for state, name, record in export(unit, lod, inputs, work):
                    files[name] = record
                    error = check_mesh(unit, state, lod, work/name, kit, doors)
                    print(f'{name} max axis error {error*1000:.6f} mm', flush=True)
        doc = dict(doors=PIN, files=files)
        (work/'hulls.json').write_bytes((json.dumps(doc, indent=2, allow_nan=False)+'\n').encode())
        work.rename(target)


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
