"""Blender. Check for parts that reappear on death, misplaced mounts and unsupported fire sockets."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from door_fit import check, probe
from door_export import DOORS, hinge, values
from asset_import_rules import read_record
from wreck_records import records, PAIRS
from wreck_door_mounts import unpose


def tree(tris):
    return BVHTree.FromPolygons(tris.reshape(-1, 3).tolist(), np.arange(tris.size//3).reshape(-1, 3).tolist(),
                                all_triangles=True)


def reopen(root, files, name):
    path = root/'Vehicles'/(name+'.json')
    check(sha256(path.read_bytes()).hexdigest() == files.pop(name), path)
    row = read_record(str(path))
    path = path.with_suffix('.fbx')
    check(sha256(path.read_bytes()).hexdigest() == row['sha256'] and row['name'] == name, path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_anim=False)
    ob, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    m = ob.data
    matrix = np.array(ob.matrix_world)
    p = values(m.vertices, 'co', 3) @ matrix[:3, :3].T + matrix[:3, 3]
    tint, = m.color_attributes
    rgb = values(tint.data, 'color', 4)[:, :3]
    check(np.isfinite(rgb).all() and np.ptp(rgb) > .01 and m.materials.keys() == ['BurntSteel'], path)
    check(len(m.polygons) == row['triangles'], path)
    lo, hi = row['bounds_min_m'], row['bounds_max_m']
    check(np.allclose([p.min(0), p.max(0)], [lo, hi], atol=.00001), path)
    return row, p[values(m.loops, 'vertex_index', 1, 'i').ravel()].reshape(-1, 3, 3)


def run(source, wrecks, root):
    release = records(wrecks, read_record)
    files = json.loads((root/'wreck_doors.json').read_bytes())
    worst = 0.
    for unit in ('adc_ltv', 'edp_ltv'):
        for state, (label, _) in PAIRS.items():
            path = source/'assets'/unit/(state+'_lod0.glb')
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(path))
            m = np.array(bpy.data.objects['hull'].matrix_world)

            name = f'SM_{unit}_{label}'
            original = release[name]
            base, carrier = reopen(root, files, name+'_carrier')
            for field in ('turret_ring_m', 'attach_m', 'separation_m'):
                check(original.get(field) == base.get(field), (name, field))
            mesh = tree(carrier)
            sites = base['attach_m']
            for point in (sites['fire'], sites['smoke'], *sites['hatches']):
                distance = mesh.find_nearest(point)[3]
                check(distance < .0002, (name, point, distance))
                worst = max(worst, distance)
            cabin = unpose(carrier, m)
            for key in DOORS:
                probe(cabin, key, name, False, False)
                for shape in ('whole', 'broken', 'bent'):
                    suffix = name+'_'+key+'_'+shape
                    part, tri = reopen(root, files, suffix)
                    check(part['state'] == label and part['unit'] == unit, suffix)
                    mount = np.asarray(part['mount_m'])
                    check(np.linalg.norm(unpose(mount, m)-hinge(key)) < .00001, suffix)
                    probe(unpose(tri+mount, m), key, suffix, shape == 'whole', True)
            print('CHECKED', name, flush=True)
    check(not files, list(files))
    print(f'PASS 78 wreck meshes, worst effect site error {1000*worst:.4f} mm', flush=True)


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
