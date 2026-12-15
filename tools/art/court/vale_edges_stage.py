"""Display edge masks and linked hedge instances in the private Vale scene."""
import hashlib
import json
import os
from pathlib import Path

import bmesh
import bpy
import numpy as np

from vale_aprons import nearest_vertex


def material(folder, record):
    m = bpy.data.materials.new('Vale soil')
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = nodes['Principled BSDF']
    point = nodes.new('ShaderNodeNewGeometry').outputs['Position']
    uv = nodes.new('ShaderNodeVectorMath')
    uv.operation = 'MULTIPLY'
    uv.inputs[1].default_value = (1/1024, -1/1024, 0)
    link(point, uv.inputs[0])
    move = nodes.new('ShaderNodeVectorMath')
    move.operation = 'ADD'
    move.inputs[1].default_value = (0, 1, 0)
    link(uv.outputs[0], move.inputs[0])

    def texture(key):
        src = folder/record[key]['file']
        if hashlib.sha256(src.read_bytes()).hexdigest() != record[key]['sha256']:
            raise ValueError(key)
        tex = nodes.new('ShaderNodeTexImage')
        tex.name = key
        tex.extension = 'EXTEND'
        tex.image = bpy.data.images.load(str(src))
        if key == 'edges':
            tex.image.colorspace_settings.name = 'Non-Color'
        link(move.outputs[0], tex.inputs[0])
        return tex.outputs[0]

    base = texture('parcels')
    marks = nodes.new('ShaderNodeSeparateColor')
    link(texture('edges'), marks.inputs[0])
    for channel, tint in zip(marks.outputs, ((.116, .123, .048), (.092, .066, .042), (.039, .038, .026))):
        mix = nodes.new('ShaderNodeMixRGB')
        link(channel, mix.inputs[0])
        link(base, mix.inputs[1])
        mix.inputs[2].default_value = (*tint, 1)
        base = mix.outputs[0]
    # Modulate the provisional parcel wash so relief is legible before ground surfacing.
    for scale in (.41, 3.7):
        noise = nodes.new('ShaderNodeTexNoise')
        link(point, noise.inputs[0])
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 6
        mul = nodes.new('ShaderNodeMixRGB')
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = .58
        link(base, mul.inputs[1])
        link(noise.outputs[0], mul.inputs[2])
        base = mul.outputs[0]
    link(base, bs.inputs[0])
    rough = nodes.new('ShaderNodeMapRange')
    link(marks.outputs[2], rough.inputs[0])
    rough.inputs[3].default_value = .91
    rough.inputs[4].default_value = .06
    link(rough.outputs[0], bs.inputs['Roughness'])
    return m


def trim(ob, predicate):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    remove = [f for f in bm.faces if predicate(f)]
    bmesh.ops.delete(bm, geom=remove, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()


def trim_tracks(ob):
    # One continuous strip has a single use. Classify the whole strip so
    # width jitter at bends cannot leave isolated track faces over the bake.
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.index_update()
    remove = []
    for face in bm.faces:
        face.tag = False
    for face in bm.faces:
        if face.tag:
            continue
        name = ob.data.materials[face.material_index].name
        if name != 'Field | track':
            if name not in ('road', 'Worn paint'):
                remove.append(face)
            continue
        group = [face]
        face.tag = True
        for f in group:
            for edge in f.edges:
                for other in edge.link_faces:
                    if not other.tag and other.material_index == face.material_index:
                        group.append(other)
                        other.tag = True
        # The private Lanes.ribbon builder appends a complete cross section
        # at each station. Each call owns its vertices, even at intersections.
        # Quad indices (m-n-2, m-n-1, m, m-1) give absolute index differences
        # (1, n+1, 1, n+1). Both long edges skip n+1 >= 2 for n >= 1.
        widths = [e.calc_length() for f in group for e in f.edges
                  if abs(e.verts[0].index-e.verts[1].index) == 1]
        if len(widths) != 2*len(group):
            bm.free()
            raise ValueError('Expected private Vale ribbon topology')
        if np.median(widths) > 1.62:
            remove.extend(group)
    bmesh.ops.delete(bm, geom=remove, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()


def apply(folder):
    library = os.environ.get('CONTENTION_CC0')
    if not library or not Path(library).is_dir():
        raise ValueError('Set CONTENTION_CC0 to the ambientCG root before rebuilding the street')
    rec = json.loads((folder/'edges.json').read_text(encoding='utf-8'))
    source = Path(bpy.data.filepath).parent/'maps/brodek_vale/map.json'
    if hashlib.sha256(source.read_bytes()).hexdigest() != rec['map_sha256']:
        raise ValueError('Wrong Vale survey')
    sc = bpy.context.scene
    # Use the same frontage generator as the Battle FBX, on the private grade.
    from vale_street import build
    from vale_plan import read
    old = sc.objects['SM_ValeStreet']
    street = build(read(source), read(source.parents[2]/'layout.json'),
                   dressing=read(source.with_name('dressing.json')))
    # vale_street.build -> vale_surfaces.finish -> vale_geometry.obj links the mesh.
    if street == old or street.type != 'MESH' or sc.objects.get(street.name) != street:
        raise ValueError('Replacement Vale street is not a new mesh linked to the scene')
    bpy.data.objects.remove(old, do_unlink=True)
    street.name = 'SM_ValeStreet'
    mat = material(folder, rec)
    h = np.zeros((1025, 1025), 'f')
    for ob in sc.collection.objects:
        if not ob.name.startswith('Land '):
            continue
        mesh = ob.data
        pts = np.empty((len(mesh.vertices), 3), 'f')
        mesh.vertices.foreach_get('co', pts.ravel())
        x, y, z = pts.T
        valid = (x>=0) & (x<=1024) & (y>=0) & (y<=1024)
        h[nearest_vertex(y[valid]), nearest_vertex(x[valid])] = z[valid]
        for i, m in enumerate(mesh.materials):
            if m.name != 'Pond':
                mesh.materials[i] = mat
    # Keep the street and narrow pedestrian links, retire the old broad ribbons.
    trim_tracks(sc.objects['Headlands and lanes'])

    def crossing(f):
        x, y, _ = f.calc_center_median()
        return 274 < x < 350 and 481 < y < 502 and abs(y-(494-(x-267)*9/71)) < 4

    trim(sc.objects['Churchyard and gardens'], crossing)
    sc.collection.children['Shelter belts'].hide_render = True
    sc.collection.children['Shelter belts'].hide_viewport = True
    assets = {tree: [m for m in bpy.data.meshes if m.name.startswith(prefix)]
              for tree, prefix in ((True, 'Autumn crown'), (False, 'Thorn and hazel'))}
    group = bpy.data.collections.new('Banks and hedges')
    sc.collection.children.link(group)
    for k, plant in enumerate(rec['hedge']):
        stock = assets[plant['tree']]
        ob = bpy.data.objects.new(plant['feature'], stock[k % len(stock)])
        x, y = plant['xy']
        ob.location = (x, y, h[nearest_vertex(y), nearest_vertex(x)]-.08)
        ob.rotation_euler.z = plant['yaw']
        scale = plant['radius']/2
        if plant['tree']:
            scale = plant['height']/12
        ob.scale = (scale, scale, plant['height']/(12 if plant['tree'] else 2.6))
        group.objects.link(ob)
