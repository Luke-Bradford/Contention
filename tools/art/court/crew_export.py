"""Write run 15-b compatible GLBs. One kit slot per part, external shared textures."""
import json
from math import pi
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from crew_back import digest, source
from crew_props import launcher, machine_gun
from crew_rules import MODELS, inspect


def make(fid, kind, state, lod, dest):
    from forms import Forms

    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = bpy.data.materials.new('Kit')
    material.diffuse_color = (.092, .083, .055, 1) if fid == 'adc' else (.066, .085, .063, 1)
    factory = machine_gun if kind == 'gpmg' else launcher
    g, shift, sockets = factory(fid, lod, state == 'deployed')
    name = f'{fid}_{kind}_{state}_lod{lod}'
    ob = Forms.create(g, name, material)
    transform = Matrix.Rotation(-pi/2, 4, 'Z') @ Matrix.Translation(shift)
    ob.data.transform(transform)
    ob.data.update()
    if ob.data.validate() or len(ob.material_slots) != 1:
        raise ValueError(name)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    path = dest/f'{name}.glb'
    result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
                                      export_yup=True, export_texcoords=True, export_normals=True,
                                      export_animations=False, export_skins=False)
    if result != {'FINISHED'}:
        raise RuntimeError(name)
    attachments = {k: [round(x, 6) for x in transform @ Vector(v)] for k, v in sockets.items()}
    facts = inspect(path.read_bytes(), state, kind, lod, attachments)
    print(name, facts, flush=True)
    return dict(level=lod, file=path.name, sha256=digest(path), attach_m=attachments, **facts)


def run(root, dest):
    source(root)
    dest.mkdir(parents=True, exist_ok=False)
    pieces = []
    for fid, kind, state, pivot in MODELS:
        lods = [make(fid, kind, state, i, dest) for i in range(3)]
        if not lods[0]['triangles'] > lods[1]['triangles'] > lods[2]['triangles']:
            raise ValueError('LOD order')
        pieces.append(dict(faction=fid, family=kind, state=state, pivot=pivot, lods=lods))
    textures = {p.name: digest(p) for p in sorted((root/'textures').glob('*_kit_*.png'))}
    if len(textures) != 6:
        raise ValueError('Expected six run 15-b kit maps')
    rec = dict(units='metres', axes='X forward, Y left, Z up, glTF stores (X,Z,-Y)',
               material='Kit', textures=textures, models=pieces)
    (dest/'manifest.json').write_text(json.dumps(rec, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
