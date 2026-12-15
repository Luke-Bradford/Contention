"""Blender 5.3. Export the fitted Vale study into a new private folder."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from court_fbx import save_json, write_fbx
from vale_intact import SIZE, WALL, ROOF, atlas, centroid, charts, digest, new_package, spill, survey


def project(mesh, slots, bounds):
    def array(collection, prop, dims, dtype='f'):
        data = np.empty((len(collection), *dims), dtype)
        collection.foreach_get(prop, data.ravel())
        return data

    points = array(mesh.vertices, 'co', (3,))
    faces = mesh.polygons
    corners = np.repeat(np.arange(len(faces)), array(faces, 'loop_total', (), 'i'))
    normals = array(faces, 'normal', (3,))[corners]
    which = array(faces, 'material_index', (), 'i')[corners]
    roofs = np.array([s in ROOF for s in slots])[which]
    uv = charts(points[array(mesh.loops, 'vertex_index', (), 'i')], normals, roofs, bounds)
    layer = mesh.uv_layers.new(name='ValeWash', do_init=False)
    layer.data.foreach_set('uv', uv.astype('f').ravel())
    mesh.update()


def paint(folder, key, record, slots):
    rgb = atlas(key, record, bool(set(slots) & {'Sheet', 'ProfileSheet'} and
                                  not set(slots) & {'Tile', 'ClayTile'}))
    path = folder/('T_Vale_'+key+'.png')
    image = bpy.data.images.new(path.stem, width=SIZE, height=SIZE, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((SIZE, SIZE, 4), 'f')
    rgba[:, :, :3] = rgb/255.
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(path)
    image.file_format = 'PNG'
    image.save()
    return path, image


def preview(mat, image):
    """Replace the study's procedural stain with exactly the exported multiplier."""
    mat = mat.copy()
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    base = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color']
    source = base
    if base.is_linked:
        previous = base.links[0].from_node
        if previous.type == 'MIX_RGB' and previous.inputs[0].is_linked:
            control = previous.inputs[0].links[0].from_node
            if control.type == 'ATTRIBUTE' and control.attribute_name == 'Weather':
                source = previous.inputs[1]
    uv = new('ShaderNodeUVMap')
    uv.uv_map = 'ValeWash'
    tex = new('ShaderNodeTexImage')
    tex.image = image
    link(uv.outputs[0], tex.inputs[0])
    gain = new('ShaderNodeVectorMath')
    gain.operation = 'SCALE'
    gain.inputs['Scale'].default_value = 1.5
    link(tex.outputs[0], gain.inputs[0])
    multiply = new('ShaderNodeVectorMath')
    multiply.operation = 'MULTIPLY'
    link(gain.outputs[0], multiply.inputs[0])
    if source.is_linked:
        link(source.links[0].from_socket, multiply.inputs[1])
    else:
        multiply.inputs[1].default_value = source.default_value[:3]
    link(multiply.outputs[0], base)
    return mat


def combined(key, ob, record):
    """Join the already bent roof details at the local origin, without moving the study."""
    scene = bpy.context.scene
    obj = bpy.data.objects.new('SM_Vale_'+key, ob.data.copy())
    scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    parts = [kind for kind in ('gutters', 'caps') if record[kind]]
    for kind in parts:
        curve = scene.objects[key+' '+kind]
        if curve.parent != ob or not np.allclose(curve.matrix_local, np.eye(4)):
            raise ValueError('Moved roof detail on '+key)
        geo = bpy.data.meshes.new_from_object(curve.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        piece = bpy.data.objects.new('detail', geo)
        scene.collection.objects.link(piece)
        piece.select_set(True)
    if parts and bpy.ops.object.join() != {'FINISHED'}:
        raise ValueError('Missing roof detail on '+key)
    return obj, ['Zinc' if p == 'gutters' else 'RidgeClay' for p in parts]


def export(folder, plot, source, record, materials):
    key = plot['id']
    ob = bpy.context.scene.objects['SM_church' if key == 'church' else key]
    centre = centroid(plot['polygon'])
    if (not np.allclose(ob.location[:2], centre, atol=.001, rtol=0)
            or not np.allclose(ob.matrix_world.to_3x3(), np.eye(3))
            or abs(ob['Weather']-record['wash']) > .00001):
        raise ValueError('Wrong pivot or finish on '+key)
    mesh = ob.data
    slots = [m.name.partition('.')[0] for m in mesh.materials]
    uv = len(mesh.uv_layers)
    if not (1 <= uv <= 3 and len(mesh.color_attributes) == 1):
        raise ValueError('Check surface channels on '+key)
    project(mesh, slots, record['bounds_m'])
    path, image = paint(folder, key, record, slots)
    obj, trims = combined(key, ob, record)
    if len(obj.material_slots) != len(slots)+len(trims):
        raise ValueError('Check roof slots on '+key)
    for i, slot in enumerate(slots+trims):
        if slot not in materials:
            # FBX uses material names. Reserve each canonical name once and give
            # the corresponding Blender shader a suffix, retaining its prefix.
            if slot in bpy.data.materials:
                suffix = 1
                while f'{slot}.study{suffix}' in bpy.data.materials:
                    suffix += 1
                bpy.data.materials[slot].name = f'{slot}.study{suffix}'
            materials[slot] = bpy.data.materials.new(slot)
            if materials[slot].name != slot:
                raise ValueError('Cannot reserve the FBX slot '+slot)
        obj.data.materials[i] = materials[slot]
    sockets = {}
    if source in {'village_cottage', 'village_barn', 'village_church'}:
        sockets['footprint_m'] = np.ptp(plot['polygon'], axis=0).tolist()
    painted = [s for s in slots if s in WALL | ROOF]
    result = write_fbx(obj, folder, plot=key, source=source, **sockets,
                       weather=dict(uv=uv, file=path.name, sha256=digest(path), slots=painted))
    bpy.data.objects.remove(obj, do_unlink=True)
    for i, slot in enumerate(slots):
        if slot in painted:
            mesh.materials[i] = preview(mesh.materials[i], image)
    return dict(mesh=result['name'], sha256=result['sha256'], texture=digest(path),
                record=digest(folder/(result['name']+'.json')), broken=spill(record) is not None)


def main(folder, render):
    scene = Path(bpy.data.filepath)
    pins = json.loads((HERE/'vale_intact_inputs.json').read_bytes())
    if scene.name != 'ValeOrganic.blend':
        raise ValueError('Open the pinned ValeOrganic.blend')
    plots = survey(scene.parent, pins)
    if folder.parent != scene.parent:
        raise ValueError('Place the new package beside the Blender study')
    for plot, _, _ in plots:
        name = 'SM_church' if plot['id'] == 'church' else plot['id']
        if 'ValeWash' in bpy.context.scene.objects[name].data.uv_layers:
            raise ValueError('Reopen the original ValeOrganic.blend before exporting again')
    with new_package(folder) as pending:
        build(pending, plots, render)


def build(folder, plots, render):
    materials = {}
    rows = {p['id']: export(folder, p, model, rec, materials) for p, model, rec in plots}
    save_json(folder/'intact.json', rows)
    if render:
        import vale_proof
        def quality(sc, _graph):
            sc.cycles.samples = 20
            sc.render.resolution_percentage = 150
            sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        bpy.app.handlers.render_init.append(quality)
        try:
            (folder/'preview').mkdir()
            vale_proof.render(folder/'preview', ['plots', 'village'])
        finally:
            bpy.app.handlers.render_init.remove(quality)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    main(Path(args[0]).resolve(), '--preview' in args)
