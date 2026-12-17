"""Check the Vale truck release and map the art axes to the runtime vehicle axes."""
from hashlib import sha256
import json
from pathlib import Path

BRIAR_NAMES = [f'SM_hedge_{i}' for i in range(7)]
CUT_NAMES = [f'SM_hedge_cut_{i}' for i in range(3)]
UNIT = 'edp_logistics'
HULL = 'SM_edp_logistics_Hull'
PARTS = {'sound': HULL, 'immobilised': HULL + '_Damaged', 'wreck': HULL + '_Wreck'}


def strip_canvas(points, faces, paint):
    """Remove the connected cloth shell and buckle the exposed rear hoops."""
    import numpy as np

    # Cloth is the only connected surface spanning the canopy from side to
    # side and front to back. Use connectivity to keep the thin ribs beside it.
    high = np.flatnonzero((points[:, 2] > 1.4) & (points[:, 1] > -.6))
    cloth = np.zeros(len(points), bool)
    cloth[high] = True
    candidates = faces[cloth[faces].all(axis=1)]
    components = np.arange(len(points))
    edges = candidates[:, [1, 2, 0]]
    while True:
        labels = components.copy()
        np.minimum.at(components, candidates, labels[edges])
        components = components[components]
        if np.array_equal(labels, components):
            break
    shells = []
    for key in np.unique(components[candidates]):
        group = np.flatnonzero(components == key)
        if np.all(np.ptp(points[group], axis=0) > (2.4, 4.8, 1.1)):
            shells.append(group)
    if len(shells) != 1:
        raise ValueError('Expected a single cargo cover')
    cloth[:] = False
    cloth[shells[0]] = True
    keep = ~cloth[faces].any(axis=1)
    if not np.array_equal(~keep, cloth[faces].all(axis=1)):
        raise ValueError('Cargo cover connected to hull')
    used, remap = np.unique(faces[keep], return_inverse=True)
    xyz = points[used].copy()
    x, y, z = xyz.T
    buckle = np.clip((z-1.52)/1., 0., 1.) * np.exp(-((y-1.86)/.85)**2)
    z -= (.62+.20*x)*buckle
    x += .24*buckle
    y -= .19*buckle
    return xyz, remap.reshape(-1, 3), paint[used]


def runtime_xyz(p):
    # Blender metres. Turn -Y forward to +X before the UE Y reflection.
    return [-p[1], p[0], p[2]]


def runtime_record(rec):
    lo, hi = rec['bounds']
    points = rec['attach_m']
    return dict(name=rec['name'], size=[rec['size'][i] for i in (1, 0, 2)],
                slots=rec['slots'], bounds_min_m=[-hi[1], lo[0], lo[2]],
                bounds_max_m=[-lo[1], hi[0], hi[2]],
                attach_m=dict(fire=runtime_xyz(points['fire']), smoke=runtime_xyz(points['smoke']),
                              hatches=[runtime_xyz(p) for p in points['hatches']]))


def checked_kit(folder, check_record):
    """Preflight all three states and both sets of dimensions before starting an import."""
    doc = json.loads((folder/'truck.json').read_bytes())
    if doc['unit'] != UNIT or [s['state'] for s in doc['states']] != list(PARTS):
        raise ValueError('Expected the three truck states in delivery order')
    jobs = []
    for state, row in zip(PARTS, doc['states']):
        name = PARTS[state]
        slot = 'BurntSteel' if state == 'wreck' else 'FieldPaint'
        if (row['name'] != name or row['unit'] != UNIT or row['slots'] != [slot] or
                row['front'] != '-Y' or row['units'] != 'metres' or not 1 <= row['triangles'] <= 40000):
            raise ValueError('Wrong truck record '+name)
        path = folder/(name+'.fbx')
        if (row != json.loads(path.with_suffix('.json').read_bytes()) or
                row['sha256'] != sha256(path.read_bytes()).hexdigest()):
            raise ValueError('Mismatched truck files '+name)
        if (len(row['attach_m']['hatches']) != 3 or
                len({tuple(p) for p in row['attach_m']['hatches']}) != 3):
            raise ValueError('Expected three distinct attachments')
        check_record(row)
        converted = runtime_record(row)
        if not (8 < converted['size'][0] < 10 and 2 < converted['size'][1] < 3.5):
            raise ValueError('Unexpected vehicle dimensions')
        jobs.append((path, converted))
    return jobs


def stage_root(project, script):
    root = Path(project).resolve(strict=True)
    if (root != Path(script).resolve(strict=True).parents[3] or
            root.parent.name != 'Court' or root.parent.parent.name != 'Saved'):
        raise ValueError('Only the private Court staging worktree can run this import')
    return root


def private_project(project, script, include_briar=False):
    root = stage_root(project, script)
    check_targets(root/'Content'/'Units'/'Vehicles', (*PARTS.values(), 'M_ValeHauler'))
    if include_briar:
        check_targets(root/'Content/Environment/Dressing/Meshes', [*BRIAR_NAMES, 'M_ValeBriar'])
    return root


def check_targets(target, names):
    if target.resolve(strict=True) != target or not target.is_dir():
        raise ValueError('Refusing a linked destination folder')
    for name in names:
        path = target/(name+'.uasset')
        if path.exists() or path.is_symlink():
            raise ValueError('Import requires a fresh staging copy')


def checked_briar(folder, check_record):
    return checked_hedges(folder, check_record, 'vale_briar.json')


def checked_thorn(folder, check_record):
    full = checked_hedges(folder, check_record, 'vale_thorn.json')
    cut = checked_hedges(folder/'Cut', check_record, 'vale_thorn_cut.json', CUT_NAMES)
    return full + cut


def checked_hedges(folder, check_record, manifest, names=BRIAR_NAMES):
    rows = json.loads((folder/'hedges.json').read_bytes())
    if (rows != json.loads(Path(__file__).with_name(manifest).read_bytes()) or
            [row['name'] for row in rows] != names):
        raise ValueError('Wrong hedge release')
    jobs = []
    for row in rows:
        path = folder/(row['name']+'.fbx')
        if (row != json.loads(path.with_suffix('.json').read_bytes()) or
                row['sha256'] != sha256(path.read_bytes()).hexdigest()):
            raise ValueError('Mismatched hedge files '+path.name)
        jobs.append((path, check_record(row)))
    return jobs
