"""Reimport a finished Vale package in empty Blender. Never load the game editor."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/'unreal')]
from asset_import_rules import read_record
from vale_intact import ROOF, WALL, digest, spill, survey


def readback(path, rec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path))
    bpy.context.view_layer.update()
    ob, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    mesh = ob.data
    mesh.calc_loop_triangles()
    uv = rec['weather'].get('uv')
    if type(uv) is not int or not 1 <= uv < len(mesh.uv_layers):
        raise ValueError('Invalid weather UV index on '+path.name)
    if (len(mesh.loop_triangles) != rec['triangles'] or
            mesh.materials.keys() != rec['slots'] or
            len(mesh.color_attributes) != 1 or
            mesh.uv_layers[uv].name != 'ValeWash'):
        raise ValueError('FBX channels or triangles on '+path.name)
    bounds = np.array([ob.matrix_world @ vertex.co for vertex in mesh.vertices])
    np.testing.assert_allclose([bounds.min(0), bounds.max(0)],
                               [rec['bounds_min_m'], rec['bounds_max_m']],
                               atol=.001, rtol=0, err_msg=path.name)
    # Joined trim slots have no weather UVs. Every textured corner must
    # sample its designated part of the sheet and stay away from the edges.
    mapped = np.empty((len(mesh.loops), 2), dtype='f')
    mesh.uv_layers[uv].data.foreach_get('uv', mapped.ravel())
    indices = np.empty(len(mesh.polygons), dtype='i')
    counts = np.empty_like(indices)
    mesh.polygons.foreach_get('material_index', indices)
    mesh.polygons.foreach_get('loop_total', counts)
    slots = np.array(rec['slots'])[np.repeat(indices, counts)]
    for names, low, high in [(ROOF, .5, 1), (WALL, 0, .5)]:
        part = mapped[np.isin(slots, list(names))]
        if len(part) and not ((part[:, 1] > low).all() and (part[:, 1] < high).all()
                              and (part[:, 0] > 0).all() and (part[:, 0] < 1).all()):
            raise ValueError('Check weather UVs on '+path.name)


def check(folder, release):
    pins = json.loads((HERE/'vale_intact_inputs.json').read_bytes())
    plots = survey(folder.parent, pins)
    listing = json.loads((folder/'intact.json').read_bytes())
    if release and listing != json.loads((HERE/'vale_intact_release.json').read_bytes()):
        raise ValueError('Delivery differs from the published hashes')
    if set(listing) != {p['id'] for p, _, _ in plots}:
        raise ValueError('Incomplete Vale release')
    triangles = 0
    for plot, source, wear in plots:
        key = plot['id']
        name = 'SM_Vale_'+key
        path = folder/(name+'.fbx')
        record = path.with_suffix('.json')
        rec = read_record(record)
        texture = folder/('T_Vale_'+key+'.png')
        expected = dict(mesh=name, record=digest(record), sha256=digest(path),
                        texture=digest(texture), broken=spill(wear) is not None)
        masks = [s for s in rec['slots'] if s in WALL | ROOF]
        if (listing[key] != expected or rec['plot'] != key or rec['source'] != source
                or rec['name'] != name or rec['sha256'] != expected['sha256']
                or not masks or rec['weather']['slots'] != masks
                or rec['weather']['file'] != texture.name
                or rec['weather']['sha256'] != expected['texture']
                or ('Zinc' in rec['slots']) != bool(wear['gutters'])
                or ('RidgeClay' in rec['slots']) != bool(wear['caps'])):
            raise ValueError('Handoff mismatch on '+key)
        readback(path, rec)
        triangles += rec['triangles']
    print(f'Checked {len(plots)} intact plots, {triangles:,} triangles')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    check(Path(args[0]).resolve(), '--release' in args)
