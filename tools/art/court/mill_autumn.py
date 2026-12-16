"""Late-autumn light, rain-darkened lanes, aging plaster and garden paths."""
import hashlib
import json
from math import pi
from pathlib import Path
import bpy
import numpy as np

from mill_grove import surface, triangles, instance
from mill_layers import check_mood, leaf_sites
from mill_site import LO, HI, elevations, road, smooth
from vale_geometry import Batch
from mathutils import Vector


def validate(scans):
    mood = check_mood()
    records = json.loads(Path(__file__).with_name('mill_autumn_inputs.json').read_bytes())
    for key, item in records.items():
        parent = scans.parent/'polyhaven/hdri' if key == mood['hdri'] else scans
        for name, digest in item['files'].items():
            if hashlib.sha256((parent/key/name).read_bytes()).hexdigest() != digest:
                raise ValueError('Unexpected art input '+name)


def dormant_ground(colours, masks):
    """Desaturate live growth and set a worn connection from the stop and the gable."""
    n = len(colours)
    axis = LO+(np.arange(n, dtype='f')+.5)*(HI-LO)/n
    x, y = np.meshgrid(axis, axis)
    rgb = colours[:, :, :3]
    value = rgb @ np.array([.24, .68, .08], 'f')
    rgb[:] = rgb*.32+value[..., None]*np.array([.718, .622, .384], 'f')
    for start, end, radius in [((516.83, 505.23), (521., 507.88), .87),
                               ((502., 449.), (511., 448.), .74),
                               ((499.05, 441.2), (498.95, 437.1), .68),
                               ((517.9, 494.86), (526., 494.86), 1.15)]:
        u, v = np.subtract(end, start)
        t = np.clip(((x-start[0])*u+(y-start[1])*v)/(u*u+v*v), 0, 1)
        d = np.hypot(x-(start[0]+t*u), y-(start[1]+t*v))
        worn = smooth(radius+.27, radius-.24, d+.065*np.sin(3.3*x+4.59*y))
        masks[:, :, 1] = np.maximum(masks[:, :, 1], .85*worn)
        masks[:, :, 3] *= 1-worn
    masks[:, :, 2] = np.clip(masks[:, :, 2]*.79+.105, 0, 1)


def treatment(mat, kind, root):
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    base = bs.inputs['Base Color']
    colour = base.links[0].from_socket if base.is_linked else tuple(base.default_value)
    world = new('ShaderNodeNewGeometry').outputs['Position']
    generated = new('ShaderNodeTexCoord').outputs['Generated']

    def inputs(node, *args):
        for i, value in enumerate(args):
            if isinstance(value, (float, int, tuple)):
                node.inputs[i].default_value = value
            else:
                link(value, node.inputs[i])
        return node.outputs[0]

    def mix(a, b, factor, blend='MIX'):
        node = new('ShaderNodeMixRGB')
        node.blend_type = blend
        def swatch(value):
            return (value, value, value, 1.) if isinstance(value, (float, int)) else value
        return inputs(node, factor, swatch(a), swatch(b))

    def math(op, *args):
        node = new('ShaderNodeMath')
        node.operation = op
        return inputs(node, *args)

    def axis(point, k):
        node = new('ShaderNodeSeparateXYZ')
        link(point, node.inputs[0])
        return node.outputs[k]

    def scale(point, vector):
        node = new('ShaderNodeVectorMath')
        node.operation = 'MULTIPLY'
        return inputs(node, point, vector)

    def ramp(a, b, low, high, x):
        return inputs(new('ShaderNodeMapRange'), x, a, b, low, high)

    def noise(freq, vec=(1., 1., 1.)):
        node = new('ShaderNodeTexNoise')
        link(scale(world, vec), node.inputs[0])
        node.inputs['Scale'].default_value = freq
        node.inputs['Roughness'].default_value = .67
        node.inputs['Detail'].default_value = 5.6
        return node.outputs[0]

    def textures(key, coords, box=False):
        result = []
        for channel in ('Color', 'Displacement', 'Roughness'):
            path = root/key/(key+'_2K-JPG_'+channel+'.jpg')
            tex = new('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(str(path), check_existing=True)
            if channel!='Color':
                tex.image.colorspace_settings.name = 'Non-Color'
            if box:
                tex.projection = 'BOX'
                tex.projection_blend = .19
            link(coords, tex.inputs[0])
            result.append(tex.outputs[0])
        return result

    if kind in ('asphalt', 'walk'):
        # Follow the actual bend, including the two centre-line breakpoints.
        x, y = axis(world, 0), axis(world, 1)
        centre = 517.
        for a, b, dx in ((431, 501, -4), (501, 563, -8), (563, 613, -10)):
            centre = math('ADD', centre, ramp(a, b, 0., dx, y))
        across = math('ABSOLUTE', math('SUBTRACT', x, centre))
    if kind == 'asphalt':
        wheel = math('ABSOLUTE', math('SUBTRACT', across, 1.46))
        wear = ramp(.82, .12, 0., 1., wheel)
        margin = ramp(2.14, 2.98, 0., 1., across)
        grit, grain, rough = textures('Road013A', scale(world, (.174, .174, 1.)))
        # Offset, mirror and rescale the fracture map between repair patches.
        other = textures('Road013A', scale(world, (-.131, .152, 1.)))
        patch = ramp(.41, .58, 0., 1., noise(.195))
        grit, grain, rough = (mix(a, b, patch) for a, b in zip((grit, grain, rough), other))
        rain = noise(.34, (2.42, .77, 1.))
        damp = math('MULTIPLY', ramp(.38, .63, .04, .97, rain), mix(.5, 1., margin))
        pool = ramp(.56, .61, 0., 1., math('MULTIPLY', rain, margin))
        colour = mix(colour, grit, .55)
        colour = mix(colour, mix(1.12, .69, wear), 1., 'MULTIPLY')
        colour = mix(colour, (.29, .345, .395, 1.), damp, 'MULTIPLY')
        colour = mix(colour, (.027, .025, .021, 1.), pool)
        rough = mix(mix(mix(rough, .48, .48), .177, damp), .038, pool)
        grain = mix(grain, .5, pool)
        amount = .026
    elif kind == 'walk':
        paver, grain, rough = textures('PavingStones151', scale(world, (.425, .425, 1.)))
        # Narrow dark joints in the flags, with intermittent sediment and wet edges.
        yj = math('ABSOLUTE', math('SINE', math('MULTIPLY', y, 3.141593)))
        joint = ramp(.025, .089, .24, 1., yj)
        edge = math('ABSOLUTE', math('SUBTRACT', across, 4.1))
        seam = math('MULTIPLY', ramp(.56, .9, 0., 1., edge), ramp(.37, .62, .05, .91, noise(1.24)))
        colour = mix(colour, paver, .57)
        colour = mix(colour, joint, .89, 'MULTIPLY')
        colour = mix(colour, (.094, .089, .062, 1.), seam)
        grain = mix(grain, joint, .41, 'MULTIPLY')
        colour = mix(colour, ramp(.28, .68, .54, .97, noise(1.13)), 1., 'MULTIPLY')
        rough = mix(rough, .37, .59)
        amount = .067
    elif kind == 'wall':
        plaster, grain, rough = textures('Plaster007', scale(world, (.317, .317, .317)), True)
        # Wind-driven rain runs vertically down the roughcast. Damp reaches
        # further up the plinth behind gutters and along porous patches.
        z = axis(generated, 2)
        rain = noise(2.25, (1., 1., .077))
        damp = math('ADD', z, ramp(.24, .73, -.069, .091, noise(1.16)))
        foot = ramp(.184, .042, 0., .91, damp)
        under = ramp(.57, .75, .14, .67, z)
        mark = math('MULTIPLY', ramp(.49, .685, .0, .74, rain), under)
        colour = mix(colour, plaster, .56, 'MULTIPLY')
        colour = mix(colour, (.33, .287, .243, 1.), mark, 'MULTIPLY')
        colour = mix(colour, (.283, .284, .207, 1.), foot, 'MULTIPLY')
        amount = .031
    elif kind == 'concrete':
        stone, grain, rough = textures('Concrete049', scale(world, (.41, .41, .41)), True)
        colour = mix(colour, stone, .47)
        colour = mix(colour, ramp(.28, .61, .36, .89, noise(2.16)), 1., 'MULTIPLY')
        rough = mix(rough, .43, .52)
        amount = .031
    else:
        # Broad patches of lichen and rain streaks over the existing tile courses.
        stain = noise(1.27, (1.28, 1.11, .46))
        moss = ramp(.535, .71, 0., .73, noise(1.76))
        colour = mix(colour, (.134, .103, .077, 1.), .19)
        colour = mix(colour, ramp(.32, .68, .49, 1.06, stain), 1., 'MULTIPLY')
        colour = mix(colour, (.112, .107, .057, 1.), moss)
        rough = ramp(.26, .68, .29, .76, stain)
        grain, amount = noise(8.4), .009
    link(colour, base)
    link(rough, bs.inputs['Roughness'])
    bump = new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = amount
    bump.inputs['Strength'].default_value = .64
    normal = bs.inputs['Normal']
    if normal.is_linked:
        link(normal.links[0].from_socket, bump.inputs['Normal'])
    link(grain, bump.inputs['Height'])
    link(bump.outputs[0], normal)


def fallen(world, h):
    rng = np.random.default_rng(9421)
    mats = [surface('Leaf fall', c, .64) for c in
            ((.151, .076, .043), (.092, .052, .031), (.244, .127, .037), (.235, .168, .079))]
    c = np.repeat(leaf_sites(world), 1070, axis=0)
    x = c[:, 0]+rng.normal(.27, .84, len(c))*c[:, 2]
    y = c[:, 1]+rng.normal(0, .72, len(c))*c[:, 2]
    u = rng.uniform(436., 580., 12400)
    x = np.concatenate((x, road(u)-rng.normal(3.69, .264, len(u))))
    y = np.concatenate((y, u))
    valid = (abs(x-road(y)) > 3.41) & (np.sin(x*.94+y*1.7)+rng.normal(0, 1.1, len(x)) > -.71)
    x, y = x[valid], y[valid]
    p = np.column_stack((x, y, elevations(h, x, y)+rng.uniform(.006, .031, len(x))))
    a = rng.uniform(0, np.pi*2, len(x))
    r = rng.uniform(.032, .09, (len(x), 1))
    tip = r*np.column_stack((np.cos(a), np.sin(a), rng.uniform(-.23, .23, len(a))))
    side = r*np.column_stack((-.56*np.sin(a), .56*np.cos(a), rng.uniform(-.36, .36, len(a))))
    faces = np.stack((p-tip, p-side, p+tip, p+tip, p+side, p-tip), axis=1)
    instance(triangles('Fallen leaves', faces, mats, np.repeat(rng.integers(0, 4, len(p)), 2)))


def delivery():
    """Parked drop-side farm trailer. All parts retire with the mapped vehicle."""
    colours = [(.033, .031, .026), (.105, .094, .077), (.086, .125, .097), (.143, .076, .037),
               (.423, .316, .171), (.374, .045, .018)]
    b = Batch([surface('Trailer', colour) for colour in colours])
    for sign in (-1, 1):
        b.rod((-.98, sign*.65, .53), (-1.95, 0., .38), .046, 1, sides=4)
        b.box(.41, sign*.57, .61, 2.91, .097, .15, 1)
        for x in (.235, .865):
            def hub(d):
                return x, sign*d, .304
            for d, end, radius, slot in ((.65, .924, .312, 0), (.915, .942, .163, 1),
                                         (.938, .959, .072, 2)):
                b.rod(hub(d), hub(end), radius, slot, sides=18)
        for j in range(5):
            b.box(-1.05+j*.723, sign*.898, 1.05, .068, .068, .79, 1)
        for j in range(4):
            b.box(.39, sign*.852, .81+j*.171, 2.98, .061, .164, 2 if j!=2 else 3)
            b.box(.39+sign*1.452, 0., .81+j*.171, .079, 1.68, .164, 2)
        b.box(1.92, sign*.71, .731, .071, .24, .119, 5)
    b.box(.39, 0., .704, 3., 1.82, .091, 3)
    b.box(-1.61, .057, .19, .081, .072, .44, 1)
    for j in range(4):
        for i in range(3):
            b.box(.26+(.36 if j%2 else 0), -.483+i*.453, .815+j*.121, 1.74, .436, .106, 4)
    return b.make('Shop delivery trailer')


def fit_props(scene, h, survey):
    """Orient the longer side to match the occupied cells in this study."""
    from mill_layers import in_patch
    props = {'car_parked': 'SM_saloon_parked', 'garage': 'SM_prop_garage',
             'hen_house': 'SM_prop_hen_house'}
    for feature in survey['features']:
        if feature['type'] not in ('vehicle', 'shed') or feature['id'] == 'bus_stop':
            continue
        pts = np.asarray(feature['polygon'])
        x, y = np.mean(pts, axis=0)
        if not in_patch(x, y):
            continue
        if feature['id'] == 'shop_delivery':
            obj = delivery()
            obj.location = (x, y, elevations(h, x, y))
        else:
            prefix = props[feature['asset']]
            obj, = [o for o in scene.objects if o.name.startswith(prefix)
                    and abs(o.location.x-x)<.1 and abs(o.location.y-y)<.1]
            box = np.array([tuple(obj.matrix_world @ Vector(c)) for c in obj.bound_box])
            dx, dy = np.ptp(box[:, :2], axis=0)
            width, depth = np.ptp(pts, axis=0)
            if width != depth and (width > depth) != (dx > dy):
                obj.rotation_euler.z += pi/2
            if feature['type'] == 'shed':
                obj.location.z = elevations(h, x, y)-.041
        obj['MapID'] = feature['id']


def apply(scene, h, scans, survey):
    fit_props(scene, h, survey)
    sky = check_mood()['hdri']
    bg = scene.world.node_tree.nodes
    bg['Environment Texture'].image = bpy.data.images.load(
        str(scans.parent/'polyhaven/hdri'/sky/(sky+'_2k.hdr')), check_existing=True)
    bg['Background'].inputs['Strength'].default_value = .719
    scene.objects['Sun'].data.energy = .67
    scene.objects['Sun'].data.angle = .38
    scene.objects['Sun'].data.color = (.987, .973, .954)
    scene.view_settings.exposure = .62
    scene.view_settings.look = 'AgX - Medium High Contrast'
    rules = {'Metalling': 'asphalt', 'Setts': 'walk', 'Binder': 'concrete',
             'LimeRender': 'wall', 'Render': 'wall', 'Tile': 'roof', 'ClayTile': 'roof',
             'ProfileSheet': 'roof', 'Sheet': 'roof'}
    seen = set()
    for obj in list(scene.objects):
        if obj.type != 'MESH':
            continue
        if obj.name == 'Street front joinery':
            treatment(obj.data.materials[8], 'concrete', scans)
        if obj.name == 'West 3 clay courses':
            for m in obj.data.materials:
                treatment(m, 'roof', scans)
        if obj.name != 'SM_ValeStreet' and 'Weather' not in obj:
            continue
        if obj.name != 'SM_ValeStreet' and not (LO <= obj.location.x <= HI and LO <= obj.location.y <= HI):
            continue
        for mat in obj.data.materials:
            key = mat.name.partition('.')[0]
            if key in rules and mat not in seen:
                treatment(mat, rules[key], scans)
                seen.add(mat)
    fallen(survey, h)
