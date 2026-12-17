"""Reopen the FBX pairs and measure the change at the moment of a knockout in Blender."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/'unreal')]
import vehicle_states
from asset_import_rules import read_record
from wreck_records import PAIRS, UNITS, records


def points(ob):
    p = np.empty((len(ob.data.vertices), 3), 'f')
    ob.data.vertices.foreach_get('co', p.ravel())
    t = np.asarray(ob.matrix_world)
    return p @ t[:3, :3].T + t[:3, 3]


def reopen(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_anim=False)
    ob, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    a = ob.data.color_attributes[0]
    c = np.empty((len(a.data), 4), 'f')
    a.data.foreach_get('color', c.ravel())
    if not np.isfinite(c).all() or np.ptp(c[:, 0]) < .04:
        raise ValueError(f'Missing range of paint on {path}')
    # Model axes after the importer's Y reflection and the battle's -90 yaw,
    # returned to run 13's Blender coordinates for comparison.
    p = points(ob)
    return np.column_stack((-p[:, 1], p[:, 0], p[:, 2]))


def run(source, root):
    rows = records(root, read_record)
    manifest = json.loads((source/'manifest.json').read_bytes())
    release = json.loads((root/'wrecks.json').read_bytes())
    worst = 0.
    for unit in UNITS:
        ring = np.asarray(manifest['assets'][unit]['turret_ring_m'])
        for state, (body, head) in PAIRS.items():
            lower, upper = f'SM_{unit}_{body}', f'SM_{unit}_{head}'
            meta = release[lower]
            path = source/meta['source']
            if hashlib.sha256(path.read_bytes()).hexdigest() != meta['source_sha256']:
                raise ValueError(path)
            hull, turret = [reopen(root/'Vehicles'/f'{name}.fbx') for name in (lower, upper)]
            if state == 'knocked_out':
                continue  # The stripped parts are meant to change silhouette.
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(path))
            objs = {ob.name: ob for ob in bpy.context.scene.objects
                    if ob.type == 'MESH' and ob.name not in ('residue', 'debris')}
            original, gun = [np.vstack([points(objs[name]) for name in group])
                             for group in vehicle_states.split_names(objs)]
            x, y, z = rows[lower]['turret_ring_m']
            origin = np.array([-y, x, z])
            error = np.max(abs(origin-ring))
            for angle in np.deg2rad([0, 29, 90, 135, 180, 271]):
                c, s = np.cos(angle), np.sin(angle)
                yaw = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
                for a, b in ((hull, original), (turret@yaw+origin, (gun-ring)@yaw+ring)):
                    error = max(error, np.max(abs(a.max(0)-b.max(0))), np.max(abs(a.min(0)-b.min(0))))
            print(f'{unit} {state} error {error*1000:.4f} mm', flush=True)
            if error > .001:
                raise ValueError(lower)
            worst = max(error, worst)
    print(f'Worst extent or ring error {worst*1000:.5f} mm')


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
