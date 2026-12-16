"""Keep metre-scale surface detail through the game camera mip range."""
import bpy

from mill_site import LO, HI


def finish(mat, root, treatment, ridge):
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    n = nodes.new
    bs = next(bs for bs in nodes if bs.type == 'BSDF_PRINCIPLED')
    base = bs.inputs[0]
    colour = base.links[0].from_socket if base.is_linked else tuple(base.default_value)
    world = n('ShaderNodeNewGeometry').outputs['Position']

    def mix(a, b, factor, blend='MIX'):
        m = n('ShaderNodeMixRGB')
        m.blend_type = blend
        for i, value in enumerate((factor, a, b)):
            if isinstance(value, (float, tuple)):
                m.inputs[i].default_value = value
            else:
                link(value, m.inputs[i])
        return m.outputs[0]

    def scale(position, vector):
        m = n('ShaderNodeVectorMath')
        m.operation = 'MULTIPLY'
        m.inputs[1].default_value = vector
        link(position, m.inputs[0])
        return m.outputs[0]

    def scan(name, point):
        m = n('ShaderNodeTexImage')
        m.image = bpy.data.images.load(str(root/name/(name+'_2K-JPG_Color.jpg')), check_existing=True)
        link(point, m.inputs[0])
        return m.outputs[0]

    def noise(size, lo, hi, point=world):
        m = n('ShaderNodeTexNoise')
        m.inputs['Scale'].default_value = size
        m.inputs['Detail'].default_value = 5.
        m.inputs['Roughness'].default_value = .69
        link(point, m.inputs[0])
        adjust = n('ShaderNodeMapRange')
        link(m.outputs[0], adjust.inputs[0])
        for i, v in enumerate((.255, .736, lo, hi), 1):
            adjust.inputs[i].default_value = v
        return adjust.outputs[0]

    if treatment == 'roof':
        # Use local metres for the tile courses. Align the rows with the long ridge.
        xyz = n('ShaderNodeTexCoord').outputs['Object']
        if ridge:
            split = n('ShaderNodeSeparateXYZ')
            link(xyz, split.inputs[0])
            combine = n('ShaderNodeCombineXYZ')
            link(split.outputs[1], combine.inputs[0])
            link(split.outputs[0], combine.inputs[1])
            xyz = combine.outputs[0]
        tile = scan('RoofingTiles012A', scale(xyz, (.266, .312, 1)))
        colour = mix(colour, tile, .43)
        colour = mix(colour, noise(.53, .47, 1.18), 1., 'MULTIPLY')
        colour = mix(colour, (.79, .866, .893, 1), 1., 'MULTIPLY')
        detail, distance = tile, .115
    elif treatment == 'wall':
        streak = noise(1.73, .52, 1.08, scale(world, (1., 1., .107)))
        colour = mix(colour, streak, .68, 'MULTIPLY')
        detail, distance = noise(13, .19, .84), .008
    elif treatment == 'sheet':
        colour = mix(colour, noise(.69, .37, 1.14), .81, 'MULTIPLY')
        detail, distance = noise(4.1, .2, .9), .011
    elif treatment == 'road':
        # Sharpen the fine aggregate over the existing wheel-path shading.
        detail = scan('Asphalt031', scale(world, (.36, .36, 1.)))
        colour = mix(colour, noise(11.1, .41, 1.46), .8, 'MULTIPLY')
        colour = mix(colour, detail, .18)
        distance = .014
    else:
        colour = mix(colour, noise(.68, .39, 1.18), .85, 'MULTIPLY')
        detail, distance = noise(10, .21, .97), .024
    if mat.name.startswith('Shoulder'):
        # Fade the last metres of the gravel fan into the same world-space
        # aggregate as the ruts. Keep the asphalt lip in the street material.
        marker = n('ShaderNodeVectorMath')
        marker.operation = 'DISTANCE'
        link(world, marker.inputs[0])
        marker.inputs[1].default_value = (504.8, 501., 11.71)
        fade = n('ShaderNodeMapRange')
        link(marker.outputs['Value'], fade.inputs[0])
        for i, v in enumerate((1.7, 5.6, .72, 0.), 1):
            fade.inputs[i].default_value = v
        grit = scan('Gravel043', scale(world, (1/3.16, 1/3.16, 1.)))
        colour = mix(colour, grit, fade.outputs[0])
    bump = n('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .62
    bump.inputs['Distance'].default_value = distance
    normal = bs.inputs['Normal']
    if normal.is_linked:
        link(normal.links[0].from_socket, bump.inputs['Normal'])
    link(detail, bump.inputs['Height'])
    link(bump.outputs[0], normal)
    link(colour, base)


def apply(scene, root):
    rules = {'Tile': 'roof', 'ClayTile': 'roof', 'LimeRender': 'wall', 'Render': 'wall',
             'RubbleStone': 'wall', 'ProfileSheet': 'sheet', 'Sheet': 'sheet'}
    done = {}
    for obj in scene.objects:
        if obj.type != 'MESH' or 'Weather' not in obj:
            continue
        x, y = obj.location[:2]
        if not (LO < x < HI and LO < y < HI):
            continue
        for i, mat in enumerate(list(obj.data.materials)):
            kind = rules.get(mat.name.partition('.')[0])
            if kind:
                ridge = int(obj['Ridge'])
                key = mat, ridge
                if key not in done:
                    variant = mat.copy()
                    finish(variant, root, kind, ridge)
                    done[key] = variant
                obj.data.materials[i] = done[key]
    for mat in scene.objects['SM_ValeStreet'].data.materials:
        key = mat.name.partition('.')[0]
        if key in ('Metalling', 'Shoulder', 'Setts', 'Dress'):
            finish(mat, root, 'road' if key == 'Metalling' else 'stone', 0)
    for mat in bpy.data.objects['Mill shop and gardens'].data.materials:
        finish(mat, root, 'stone', 0)
