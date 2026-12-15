"""Export the artwork with a record for the shared mesh importer."""
import hashlib
import json
import numpy as np


def save_json(path, doc):
    path.write_text(json.dumps(doc, indent=2, allow_nan=False)+'\n', encoding='utf8')


def write_fbx(ob, root, **metadata):
    import bpy
    root.mkdir(parents=True,exist_ok=True)
    name = ob.name
    if not name.isidentifier():
        raise ValueError(name)
    path = root/(name+'.fbx')
    bpy.ops.object.select_all(action='DESELECT')
    ob.location = (0,0,0)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.context.view_layer.update()
    lo, hi = np.min(ob.bound_box,0), np.max(ob.bound_box,0)
    if np.any(hi <= lo):
        raise ValueError(name+' has empty bounds')
    result = bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,mesh_smooth_type='FACE',
        axis_forward='-Y',axis_up='Z',apply_scale_options='FBX_SCALE_NONE',bake_anim=False,
        embed_textures=False,path_mode='STRIP',colors_type='LINEAR',use_custom_props=False)
    if result != {'FINISHED'}:
        raise RuntimeError(name)
    mesh = ob.data
    mesh.calc_loop_triangles()
    record = dict(name=name,units='metres',front='-Y',size=(hi-lo).tolist(),
        bounds=[lo.tolist(),hi.tolist()],slots=[s.material.name for s in ob.material_slots],
        triangles=len(mesh.loop_triangles),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**metadata)
    save_json(path.with_suffix('.json'),record)
    return record
