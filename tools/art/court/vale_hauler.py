"""Bake the Motorpool EDP supply truck for the Vale battle review in background Blender."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_export import array_mesh
from combat_sockets import roof_sites
from court_fbx import save_json, write_fbx
from wreck_lod import load
from wreck_shape import cluster
from vale_hauler_rules import strip_canvas

UNIT = 'edp_logistics'
SOURCE_OBJECTS = {'Axle 1', 'Axle 2', 'Axle 3', 'Hauler | Cab and bed', 'Freight | Tilt',
                  'Fleet numeral 093', 'Fleet numeral 093.001', 'Field finish'}


def exterior(path):
    """Bake the packed shaders on the original UVs before merging the body and running gear."""
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 2
    scene.cycles.device = 'CPU'
    scene.render.bake.target = 'VERTEX_COLORS'
    scene.render.bake.use_selected_to_active = False
    bpy.ops.object.select_all(action='DESELECT')
    deps = bpy.context.evaluated_depsgraph_get()
    pieces = []
    for name in sorted(SOURCE_OBJECTS):
        source = scene.objects[name]
        mesh = bpy.data.meshes.new_from_object(source.evaluated_get(deps), preserve_all_data_layers=True,
                                              depsgraph=deps)
        mesh.transform(source.matrix_world)
        for attr in list(mesh.color_attributes):
            mesh.color_attributes.remove(attr)
        paint = mesh.color_attributes.new(name='Paint', type='FLOAT_COLOR', domain='CORNER')
        mesh.color_attributes.active_color = paint
        obj = bpy.data.objects.new('Bake '+name, mesh)
        scene.collection.objects.link(obj)
        obj.select_set(True)
        pieces.append(obj)
    for mat in {m for obj in pieces for m in obj.data.materials if m}:
        tree = mat.node_tree
        if tree is None:
            raise ValueError(mat.name)
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
        color = shader.inputs['Base Color']
        emit = tree.nodes.new('ShaderNodeEmission')
        if color.is_linked:
            tree.links.new(color.links[0].from_socket, emit.inputs['Color'])
        else:
            emit.inputs['Color'].default_value = color.default_value
        tree.links.new(emit.outputs[0], output.inputs['Surface'])
    bpy.context.view_layer.objects.active = pieces[0]
    if bpy.ops.object.bake(type='EMIT') != {'FINISHED'}:
        raise ValueError('Material bake failed')
    result = []
    for obj in pieces:
        mesh = obj.data
        mesh.calc_loop_triangles()
        xyz = np.empty((len(mesh.vertices), 3), 'f')
        mesh.vertices.foreach_get('co', xyz.ravel())
        rgb = np.empty((len(mesh.loops), 4), 'f')
        mesh.color_attributes['Paint'].data.foreach_get('color', rgb.ravel())
        faces = np.empty((len(mesh.loop_triangles), 3), 'i')
        mesh.loop_triangles.foreach_get('loops', faces.ravel())
        index = np.empty(len(mesh.loops), 'i')
        mesh.loops.foreach_get('vertex_index', index)
        if obj.name == 'Bake Freight | Tilt':
            # The mirrored half of the canvas faces inwards. The original shader
            # shows both sides. Keep the single-sided battle material and flip
            # just that half, excluding the metal stays and lashings.
            back = [t.index for t in mesh.loop_triangles
                    if t.material_index == 1 and t.center.y > 0]
            if not back:
                raise ValueError('Missing mirror half')
            faces[back] = faces[back, ::-1]
        if not np.isfinite(rgb).all() or rgb[:, :3].max() < .001:
            raise ValueError('Empty colour bake '+obj.name)
        print(obj.name, len(faces), np.round(np.percentile(rgb[:, :3], [5, 50, 95]), 4))
        points = xyz[index][:, [1, 0, 2]] * [1., -1., 1.]
        result.append((points, faces, np.clip(rgb[:, :3], 0., 1.)))
    floor = min(x[:, 2].min() for x, _, _ in result)
    for p, _, _ in result:
        p[:, 2] -= floor
    return result


def publish(dest, state, groups):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    suffix = {'sound': '', 'immobilised': '_Damaged', 'wreck': '_Wreck'}[state]
    name = 'SM_'+UNIT+'_Hull'+suffix
    slot = 'BurntSteel' if state == 'wreck' else 'FieldPaint'
    obj = array_mesh(name, groups, slot)
    cloud = np.vstack([v for v, _, _ in groups])
    sites = roof_sites(groups, np.ptp(cloud[:, 1]), [(0., -1.72), (0., .97), (.35, -2.35)])
    rec = write_fbx(obj, dest, unit=UNIT, state=state,
                    attach_m={'fire': sites[0], 'smoke': sites[1], 'hatches': sites})
    print(state, rec['triangles'], rec['size'], rec['attach_m'], flush=True)
    load(dest/(name+'.fbx'), rec)
    return rec


def make(court, dest):
    model = court/'Field/Motorpool/Yard/edp_logistics.blend'
    burnt = court/'Combat/Import/Vehicles/SM_edp_logistics_burnt.fbx'
    record = json.loads(burnt.with_suffix('.json').read_bytes())
    if record['unit'] != UNIT or record['sha256'] != sha256(burnt.read_bytes()).hexdigest():
        raise ValueError('Incorrect wreck source')
    dest.mkdir(parents=True, exist_ok=False)
    parts = [cluster(*part, .036) for part in exterior(model)]
    states = [publish(dest, 'sound', parts)]
    # Front suspension gives way, with the wheel on one side taking most of the load.
    for points, _, paint in parts:
        x, y, z = points.T
        drop = np.clip((1-y)/4, 0, 1)*(.18+.09*x)
        z -= drop*np.clip(z/.65, 0, 1)
        paint *= (1.-.6*drop)[:, None]
    states.append(publish(dest, 'immobilised', parts))
    _, mesh = load(burnt, record)
    states.append(publish(dest, 'wreck', [cluster(*strip_canvas(*mesh), .045)]))
    save_json(dest/'truck.json', dict(unit=UNIT, exterior_sha256=sha256(model.read_bytes()).hexdigest(),
                                      wreck_sha256=record['sha256'], states=states))


if __name__ == '__main__':
    a, b = sys.argv[sys.argv.index('--')+1:]
    make(Path(a).resolve(), Path(b).resolve())
