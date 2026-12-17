"""Blender. Reopen the private kit, compare to #634 and probe the actual window and sill openings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from door_export import CM, DOORS, hinge, values


def check(ok, context):
    if not ok:
        raise ValueError(context)


def load(path, record=None):
    if record:
        check(sha256(path.read_bytes()).hexdigest() == record['sha256'], path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors='SRGB', use_anim=False)
    ob, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    mesh = ob.data
    matrix = np.array(ob.matrix_world)
    xyz = values(mesh.vertices, 'co', 3) @ matrix[:3, :3].T + matrix[:3, 3]
    ids = values(mesh.loops, 'vertex_index', 1, 'i').ravel()
    uv, pivot, anim = [values(layer.data, 'uv', 2) for layer in mesh.uv_layers]
    spin = np.column_stack((pivot, anim))
    if record:
        check(mesh.materials.keys() == ['ltv_vehicle'], path)
        colour, = mesh.color_attributes
        tint = values(colour.data, 'color', 4)
        check(np.isfinite(tint).all() and np.ptp(tint[:, :3]) > .01 and np.ptp(uv) > .01, path)
        check(len(mesh.polygons) == record['triangles'], path)
        p = xyz*CM
        check(np.allclose([p.min(0), p.max(0)], record['bounds_cm'], atol=.001), path)
        if 'carrier' not in path.name:
            check(not spin.any(), path)
            if path.stem.endswith('lod0'):
                expected = {'plate', 'glass'} if '_whole_' in path.name else {'plate'}
                check(set(record['faces_cm']) == expected, path)
                triangles = p[ids].reshape(-1, 3, 3)
                for pair in record['faces_cm'].values():
                    check(len(pair) == 2, path)
                    for t in pair:
                        check(np.min(np.max(np.abs(triangles-t), axis=(1, 2))) < .001, path)
        if 'rest' in record:
            rest = record['rest']
            up = np.asarray(rest['up'])
            height = (p-rest['contact_cm']) @ up
            contact = np.unique(p[height < .02], axis=0)
            check(height.min() > -.02 and np.linalg.matrix_rank(contact-contact.mean(0), tol=.05) >= 2, path)
            check(np.linalg.norm(np.cross(np.subtract(rest['centre_cm'], rest['contact_cm']), up)) < .001, path)
    return xyz[ids].reshape(-1, 3, 3), spin[spin[:, 2] > 0]


def probe(faces, key, tag, glazed, shut):
    """Trace from outside to just inside the seal. Stop short of the seats."""
    pin = hinge(key)
    side = np.sign(pin[1])
    x = -.17 if key.endswith('front') else -1.59
    tree = BVHTree.FromPolygons(faces.reshape(-1, 3).tolist(),
                                np.arange(3*len(faces)).reshape(-1, 3).tolist(), all_triangles=True)
    for z, expected in ((1.94, glazed), (1.46, shut)):
        hit = tree.ray_cast((x, side*1.45, z), (0, -side, 0), .60)[0]
        check((hit is not None) == expected, (key, tag, z, hit))


def deviation(source, target):
    a, b = [np.unique(points.reshape(-1, 3), axis=0) for points in (source, target)]
    tree = KDTree(len(b))
    for i, p in enumerate(b):
        tree.insert(p, i)
    tree.balance()
    return max(tree.find(p)[2] for p in a)


def run(battle, root):
    record = json.loads((root/'doors.json').read_bytes())
    files = record['files']

    def read(name):
        return load(root/name, files.pop(name))

    worst = 0.
    for unit in ('adc_ltv', 'edp_ltv'):
        for lod in range(3):
            skins = {}
            for key in DOORS:
                for shape in ('whole', 'broken', 'bent'):
                    name = f'{unit}_{key}_{shape}_lod{lod}.fbx'
                    piece, _ = read(name)
                    probe(piece+hinge(key), key, name, shape == 'whole', True)
                    if shape == 'whole':
                        skins[key] = piece
            for state in ('intact', 'damaged'):
                base = f'{unit}_{state}'
                mount = record['mounts'][base]
                carrier, wheels = read(f'{base}_carrier_lod{lod}.fbx')
                original, before = load(battle/f'{base}_hull_lod{lod}.fbx')
                check(len(wheels) and len(wheels) == len(before)
                      and np.allclose(wheels, before, atol=.00001), (base, lod, 'wheel UVs'))
                # Undo the attitude of the immobilised cabin and test each empty opening.
                r = np.array(mount['rotation'])
                check(np.allclose(r @ r.T, np.eye(3), atol=1e-6) and np.linalg.det(r) > 0, base)
                assembled = [carrier]
                for key, skin in skins.items():
                    pin = np.asarray(mount['pins_cm'][key])
                    local = (carrier*CM-pin) @ r / CM + hinge(key)
                    probe(local, key, base, False, False)
                    assembled.append(((skin*CM) @ r.T+pin)/CM)
                if state == 'intact':
                    full = np.concatenate(assembled)
                    error = max(deviation(original, full), deviation(full, original))
                    check(error < .00001, (base, lod, error))
                    worst = max(worst, error)
                else:
                    # The source still has both left doors. Verify the baked lean against those vertices.
                    for key, skin in skins.items():
                        if key.startswith('pos'):
                            mounted = ((skin*CM) @ r.T+mount['pins_cm'][key])/CM
                            check(deviation(mounted, original) < .00001, (base, lod, key))
                print('FIT', base, lod, len(wheels), flush=True)
    check(not files, list(files))
    print(f'DOORS PASS 84 FBXs. Worst intact surface vertex offset {worst*1000:.6f} mm')


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
