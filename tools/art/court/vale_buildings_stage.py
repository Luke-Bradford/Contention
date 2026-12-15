"""Age the private intact Vale exteriors and record the geometry controls."""
import hashlib
import json
from pathlib import Path

import bpy
import bmesh
import numpy as np

from vale_buildings import deflection, fit, spanning_roof


def stain(mat, roof):
    """Roof repairs and bleaching, wind-driven runoff and ground splash."""
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    point = new('ShaderNodeNewGeometry').outputs['Position']
    local = new('ShaderNodeVectorTransform')
    local.vector_type = 'POINT'
    local.convert_from = 'WORLD'
    local.convert_to = 'OBJECT'
    link(point, local.inputs[0])
    split = new('ShaderNodeSeparateXYZ')
    link(local.outputs[0], split.inputs[0])

    def noise(scale, stretch):
        vector = new('ShaderNodeVectorMath')
        vector.operation = 'MULTIPLY'
        vector.inputs[1].default_value = (1, 1, stretch)
        link(point, vector.inputs[0])
        n = new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = 4.8
        n.inputs['Roughness'].default_value = .67
        link(vector.outputs[0], n.inputs[0])
        return n.outputs[0]

    def remap(socket, bounds):
        m = new('ShaderNodeMapRange')
        link(socket, m.inputs[0])
        for i, v in enumerate(bounds, 1):
            m.inputs[i].default_value = v
        return m.outputs[0]

    def multiply(value, factor):
        mix = new('ShaderNodeMixRGB')
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1
        if isinstance(value, tuple):
            mix.inputs[1].default_value = value
        else:
            link(value, mix.inputs[1])
        link(factor, mix.inputs[2])
        return mix.outputs[0]

    base = bs.inputs[0]
    colour = base.links[0].from_socket if base.is_linked else tuple(base.default_value)
    if roof:
        # Break the uniform clay with discoloured courses and local patching.
        colour = multiply(colour, remap(noise(.63, .75), (.34, .67, .46, 1.13)))
        colour = multiply(colour, remap(noise(4.7, 1), (.28, .72, .62, 1.23)))
        if mat.name.startswith(('ClayTile', 'Tile', 'RoofSlate')):
            axis = new('ShaderNodeAttribute')
            axis.attribute_type = 'OBJECT'
            axis.attribute_name = 'Ridge'
            cells = new('ShaderNodeCombineXYZ')
            for i, pitch in enumerate((.216, .29)):
                chooser = new('ShaderNodeMixRGB')
                link(axis.outputs['Fac'], chooser.inputs[0])
                link(split.outputs[i], chooser.inputs[1])
                link(split.outputs[1-i], chooser.inputs[2])
                freq = new('ShaderNodeMath')
                freq.operation = 'DIVIDE'
                link(chooser.outputs[0], freq.inputs[0])
                freq.inputs[1].default_value = pitch
                cell = new('ShaderNodeMath')
                cell.operation = 'FLOOR'
                link(freq.outputs[0], cell.inputs[0])
                link(cell.outputs[0], cells.inputs[i])
                seam = new('ShaderNodeMath')
                seam.operation = 'FRACT'
                link(freq.outputs[0], seam.inputs[0])
                colour = multiply(colour, remap(seam.outputs[0], (0, .16, .35, 1.)))
            tiles = new('ShaderNodeTexWhiteNoise')
            link(cells.outputs[0], tiles.inputs[0])
            colour = multiply(colour, remap(tiles.outputs[0], (0, 1, .59, 1.47)))
    else:
        runoff = remap(noise(1.91, .102), (.26, .55, .69, 1.04))
        broad = remap(noise(.47, .36), (.29, .61, .78, 1.09))
        splash = remap(split.outputs[2], (.21, 1.55, .66, 1.))
        colour = multiply(multiply(multiply(colour, runoff), broad), splash)
    amount = new('ShaderNodeAttribute')
    amount.attribute_type = 'OBJECT'
    amount.attribute_name = 'Weather'
    fade = new('ShaderNodeMixRGB')
    link(amount.outputs['Fac'], fade.inputs[0])
    if base.is_linked:
        link(base.links[0].from_socket, fade.inputs[1])
    else:
        fade.inputs[1].default_value = tuple(base.default_value)
    link(colour, fade.inputs[2])
    link(fade.outputs[0], base)


def segment(mesh, rec):
    # Split spanning deck and flashing faces before bending the individual tiles.
    # A long backing triangle would otherwise bridge the trough at midspan.
    bm = bmesh.new()
    bm.from_mesh(mesh)
    axis = rec['axis']
    normal = [0, 0, 0]
    normal[axis] = 1
    lo, hi = rec['bounds_m']
    for x in np.arange(lo[axis]+.74, hi[axis], .74):
        point = [0, 0, 0]
        point[axis] = x
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                               plane_co=point, plane_no=normal, dist=.00001)
    bm.to_mesh(mesh)
    bm.free()


def apply(folder):
    source = Path(bpy.data.filepath).parent/'maps/brodek_vale/map.json'
    plan = source.read_bytes()
    world = json.loads(plan)
    scene = bpy.context.scene
    names = [f['id'] for f in world['features'] if f['type']=='building']
    if len(names) != 45 or len(set(names)) != len(names):
        raise ValueError('Expected the 45 Vale exteriors')
    objects = {k: scene.objects['SM_church' if k == 'church' else k] for k in names}
    if any('Weather' in ob for ob in objects.values()):
        raise ValueError('Reopen the original study before aging the houses again')
    metal = bpy.data.materials.new('Oxidised zinc')
    metal.use_nodes = True
    shader = metal.node_tree.nodes.get('Principled BSDF')
    shader.inputs[0].default_value = (.051, .049, .035, 1)
    shader.inputs['Roughness'].default_value = .54
    clay = bpy.data.materials.new('Reclaimed ridge tiles')
    clay.use_nodes = True
    clay.node_tree.nodes.get('Principled BSDF').inputs[0].default_value = (.188, .051, .021, 1)
    instances, aged = {}, set()
    for key, ob in objects.items():
        mesh = ob.data = ob.data.copy()
        co = np.empty((len(mesh.vertices), 3), 'f')
        mesh.vertices.foreach_get('co', co.ravel())
        tile_slots = [i for i, m in enumerate(mesh.materials)
                      if m.name.partition('.')[0] in ('Tile', 'ClayTile')]
        tile = [i for p in mesh.polygons if p.material_index in tile_slots for i in p.vertices]
        rec = fit(key, co, co[tile])
        instances[key] = rec
        ob['Weather'] = rec['wash']
        ob['Ridge'] = float(rec['axis'])
        # The sheet-metal stores also have a continuous underlay spanning
        # the roof. Keep it registered to the ribs when the span bends.
        if spanning_roof(bool(tile), (m.name for m in mesh.materials)):
            segment(mesh, rec)
            co = np.empty((len(mesh.vertices), 3), 'f')
            mesh.vertices.foreach_get('co', co.ravel())
        co[:, 2] += deflection(co, rec)
        mesh.vertices.foreach_set('co', co.ravel())
        mesh.update()
        for mat in mesh.materials:
            if mat in aged or not mat.use_nodes:
                continue
            roof = mat.name.startswith(('ClayTile', 'Tile', 'ProfileSheet', 'Sheet', 'RoofSlate'))
            if roof or mat.name.startswith(('LimeRender', 'Render', 'FiredBrick', 'RubbleStone', 'TimberBoard')):
                stain(mat, roof)
                aged.add(mat)
        for kind, finish, radius in [('gutters', metal, .075), ('caps', clay, .113)]:
            if not rec[kind]:
                continue
            curve = bpy.data.curves.new(key+' '+kind, type='CURVE')
            curve.dimensions = '3D'
            curve.bevel_depth = radius
            curve.bevel_resolution = 1
            curve.use_fill_caps = True
            for line in rec[kind]:
                spline = curve.splines.new('POLY')
                spline.points.add(len(line)-1)
                for pt, xyz in zip(spline.points, line):
                    pt.co = (*xyz, 1)
            curve.materials.append(finish)
            part = bpy.data.objects.new(key+' '+kind, curve)
            part.parent = ob
            scene.collection.objects.link(part)
    record = dict(map_sha256=hashlib.sha256(plan).hexdigest(), buildings=instances)
    tmp = folder/'wear.tmp'
    try:
        tmp.write_text(json.dumps(record, indent=1)+'\n', encoding='utf-8')
        tmp.replace(folder/'wear.json')
    finally:
        tmp.unlink(missing_ok=True)
