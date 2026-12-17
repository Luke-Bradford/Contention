"""Export only the removable load cover. Use the vehicle datum for every state."""
from math import pi
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court_fbx import save_json, write_fbx
from truck_stage import body
from truck_timing import COVER_FRAMES, POINT


def export(court, dest):
    src = court/'Field/Motorpool/Yard/adc_logistics.blend'
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    cover = body(bpy.context.scene)[0]
    rotation = Matrix.Rotation(-pi/2, 4, 'Z')
    handoff = {'asset': 'adc_logistics', 'part': 'cargo_cover', 'front': '-Y', 'units': 'metres',
               'presentation_only': True, 'states': []}
    names = ('DustPaint', 'DarkSteel', 'Canvas', 'Char')
    mats = [bpy.data.materials.new(label) for label in names]
    dest.mkdir(parents=True, exist_ok=False)
    for index, (ob, frame) in enumerate(zip(cover, COVER_FRAMES, strict=True)):
        mesh = ob.data
        mesh.transform(rotation @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        ob.name = f'SM_adc_logistics_cover_{index}'
        ids = sorted({f.material_index for f in mesh.polygons})
        if not mesh.uv_layers or ids != ([0, 2, 3, 6] if index else [0, 2, 3]):
            raise ValueError(f'Check {ob.name} UV and material bindings, got IDs {ids}')
        slots = [ids.index(face.material_index) for face in mesh.polygons]
        mesh.materials.clear()
        for mat in mats[:len(ids)]:
            mesh.materials.append(mat)
        for face, slot in zip(mesh.polygons, slots, strict=True):
            face.material_index = slot
        mesh.update()
        bpy.context.view_layer.update()
        rec = write_fbx(ob, dest, state=index, unit='adc_logistics',
                        attach_m={'fire': [POINT[1], -POINT[0], POINT[2]]})
        if not rec['triangles']:
            raise ValueError('Empty cover')
        handoff['states'].append(dict(mesh=ob.name, study_frame=frame, sha256=rec['sha256']))
    save_json(dest/'covers.json', handoff)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    export(*[Path(key).resolve() for key in args])
