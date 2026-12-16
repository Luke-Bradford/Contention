"""Blender background export, then read the actual FBXs in clean scenes."""
from pathlib import Path
import json
import shutil
import sys
from tempfile import TemporaryDirectory

import bpy
import bmesh
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/'unreal')]
from asset_import_rules import read_record
from court_fbx import save_json, write_fbx
from vale_farmsteads import COTTAGES, INTACT, MAP, PROFILES, reshape, sha, shelter, survey


def load_mesh(path, row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_custom_normals=False)
    bpy.context.view_layer.update()
    ob, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    mesh = ob.data
    mesh.calc_loop_triangles()
    if (mesh.materials.keys() != row['slots'] or len(mesh.loop_triangles) != row['triangles']
            or mesh.uv_layers[3].name != 'ValeWash' or len(mesh.color_attributes) != 1
            or not np.allclose(ob.matrix_world, np.eye(4), atol=.0001)):
        raise ValueError('Check channels and units on '+path.name)
    np.testing.assert_allclose([np.min(ob.bound_box, 0), np.max(ob.bound_box, 0)],
                               [row['bounds_min_m'], row['bounds_max_m']], atol=.001, rtol=0)
    return ob


def move_stack(bm, distance):
    # Only translate complete connected components of the chimney, including
    # flashing and cap. Never stretch the adjacent tiles along the ridge.
    seen = set()
    moved = 0
    for vert in bm.verts:
        if vert in seen:
            continue
        todo, part = [vert], []
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.add(v)
                part.append(v)
                todo.extend(e.other_vert(v) for e in v.link_edges)
        if all(-2.31 < v.co.x < -1.05 and .28 < v.co.y < 1.42 and v.co.z > 5.14 for v in part):
            for v in part:
                v.co.x += distance
            moved += len(part)
    if not moved:
        raise ValueError('Cottage stack missing')


def extend(ob, key):
    mesh = ob.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if key in COTTAGES:
        move_stack(bm, PROFILES[key][2])
    points = reshape(np.array([v.co[:] for v in bm.verts]), key)
    for v, p in zip(bm.verts, points, strict=True):
        v.co = p
    uv = [bm.loops.layers.uv[layer.name] for layer in mesh.uv_layers]
    attr = mesh.color_attributes[0]
    colours = bm.loops.layers.float_color if attr.data_type == 'FLOAT_COLOR' else bm.loops.layers.color
    colour = colours[attr.name]
    indices = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
    # One weathered tint per board so the faces of a piece match.
    for i, (slot, corners) in enumerate(shelter(key)):
        verts = [bm.verts.new(p) for p in corners]
        for face in indices:
            order = face[::-1] if key in COTTAGES else face
            f = bm.faces.new([verts[j] for j in order])
            f.material_index = mesh.materials.find(slot)
            f.normal_update()
            axes = [a for a in range(3) if a != np.argmax(np.abs(f.normal))]
            for loop in f.loops:
                p = loop.vert.co
                u, v = (p[a] for a in axes)
                loop[uv[0]].uv = (u, v)
                loop[uv[1]].uv = (.5+.04*p.x, .5+.055*p.y)
                loop[uv[2]].uv = (.5, .5)
                loop[uv[3]].uv = ((.5+.055*p.x, .75+.04*p.y) if slot == 'Sheet'
                                  else (.25+.074*p.y, .052+.054*p.z))
                value = .63+.12*np.sin(i*4.23)
                loop[colour] = (value, value*.94, value*.87, 1.)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def export(src, folder):
    if sha(src/'intact.json') != INTACT:
        raise ValueError('Use the released Intact study')
    listing = json.loads((src/'intact.json').read_bytes())
    rows = survey()
    for key, plot in rows.items():
        pin = listing[key]
        path = src/(pin['mesh']+'.fbx')
        sidecar = path.with_suffix('.json')
        row = read_record(sidecar)
        if (row['weather']['file'] != 'T_Vale_'+key+'.png' or
                row['weather']['uv'] != 3 or row['weather']['sha256'] != pin['texture']):
            raise ValueError('Unexpected weather record '+key)
        mask = src/row['weather']['file']
        if (row['plot'] != key or row['source'] != plot['source'] or
                row['footprint_m'] != plot['footprint_m'] or sha(path) != pin['sha256']
                or sha(sidecar) != pin['record'] or sha(mask) != pin['texture']):
            raise ValueError('Different input on '+key)
        ob = load_mesh(path, row)
        extend(ob, key)
        ob.name = 'SM_'+row['source']+'_'+key
        shutil.copyfile(mask, folder/mask.name)
        rec = write_fbx(ob, folder, plot=key, source=row['source'],
                        footprint_m=plot['footprint_m'], weather=row['weather'])
        fbx = folder/(rec['name']+'.fbx')
        record = fbx.with_suffix('.json')
        check = read_record(record)
        loaded = load_mesh(fbx, check)
        if loaded.data.materials.keys() != row['slots'] or sha(fbx) != rec['sha256']:
            raise ValueError('Changed slots or digest on '+key)
        plot.update(mesh=rec['name'], sha256=rec['sha256'], record=sha(record),
                    weather=mask.name, texture=sha(folder/mask.name), triangles=rec['triangles'])
    save_json(folder/'farmsteads.json', dict(map_sha256=sha(MAP), plots=rows))


def main(src, dest):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest.parent) as temp:
        pending = Path(temp)/'farmsteads'
        pending.mkdir()
        export(src, pending)
        pending.rename(dest)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if len(args) != 2:
        raise SystemExit('Expected -- INTACT_SOURCE NEW_OUTPUT_DIRECTORY')
    main(*(Path(arg).resolve() for arg in args))
