"""Render the hot outcome at the exact same poses as the cold truck."""
from hashlib import sha256
import json
from math import cos, sin
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_rules import END, FPS
from bodywork_stage import BASE, sphere, stage
from cab_effects import LAMPS, SPAN
from cab_fire import (CENTRE, FINISH, FRAMES, IGNITE, REACH_ROAD, RECT, ROAD, SIZE, START, STEP,
                      TAIL_CENTRE, TAIL_COUNT, TAIL_SIZE, TAIL_START, TAIL_STEP, lights, smooth)


def multiply(tree, x, y):
    node = tree.nodes.new('ShaderNodeMath')
    node.operation = 'MULTIPLY'
    for port, source in zip(node.inputs[:2], (x, y), strict=True):
        if isinstance(source, (float, int)):
            port.default_value = source
        else:
            tree.links.new(source, port)
    return node.outputs[0]


def ramp(tree, source, first, last):
    node = tree.nodes.new('ShaderNodeMapRange')
    tree.links.new(source, node.inputs['Value'])
    node.inputs[1].default_value = first
    node.inputs[2].default_value = last
    return node.outputs[0]


def plume(scene, cache):
    grid = bpy.data.volumes.new('Cab flow')
    grid.filepath = str(cache/'fluid_data_0001.vdb')
    grid.is_sequence = True
    grid.frame_start = START
    grid.frame_duration = FRAMES
    grid.render.step_size = .059
    obj = bpy.data.objects.new('Door and windscreen plume', grid)
    scene.collection.objects.link(obj)
    offset = tuple(p-s*.5+STEP*.5 for s, p in zip(SIZE, CENTRE, strict=True))
    obj.matrix_world = BASE @ Matrix.Translation(offset)
    mat = bpy.data.materials.new('Charcoal and flame')
    mat.use_nodes = True
    grid.materials.append(mat)
    tree = mat.node_tree
    tree.nodes.remove(tree.nodes['Principled BSDF'])
    vol = tree.nodes.new('ShaderNodeVolumePrincipled')
    tree.links.new(vol.outputs['Volume'], tree.nodes['Material Output'].inputs['Volume'])
    vol.inputs['Color'].default_value = (.104, .097, .092, 1)
    vol.inputs['Anisotropy'].default_value = .21
    # Fade in local domain space so there is no rectangular cutoff in the sky.
    local = tree.nodes.new('ShaderNodeTexCoord')
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(local.outputs['Object'], split.inputs[0])
    fade = ramp(tree, split.outputs[2], SIZE[2]-.73, SIZE[2]-3.78)
    for axis in (0, 1):
        fade = multiply(tree, fade, ramp(tree, split.outputs[axis], .27, 1.5))
        fade = multiply(tree, fade, ramp(tree, split.outputs[axis], SIZE[axis]-.27, SIZE[axis]-1.5))
    # Preserve density and flame as independent channels. Detail moves up
    # through the 3D grid rather than changing with the camera.
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = 3.8
    noise.inputs['Detail'].default_value = 4.
    noise.inputs['Distortion'].default_value = .23
    offset = tree.nodes.new('ShaderNodeVectorMath')
    offset.operation = 'ADD'
    tree.links.new(local.outputs['Object'], offset.inputs[0])
    tree.links.new(offset.outputs[0], noise.inputs['Vector'])
    variation = ramp(tree, noise.outputs[0], .27, .64)
    # Thin the outer fringe below the roof. A thick blanket here obscures
    # the cab pillars, particularly from the front quarter.
    fringe = ramp(tree, split.outputs[1], 3.26, 4.32)
    low = ramp(tree, split.outputs[2], 1.04, 1.85)
    high = ramp(tree, split.outputs[2], 3.81, 2.84)
    near = multiply(tree, low, high)
    layer = tree.nodes.new('ShaderNodeMixRGB')
    tree.links.new(near, layer.inputs[0])
    layer.inputs[1].default_value = (1., 1., 1., 1.)
    tree.links.new(fringe, layer.inputs[2])
    edge = layer.outputs[0]
    density = multiply(tree, multiply(tree, variation, fade), 8.7)
    density = multiply(tree, density, edge)
    tree.links.new(density, vol.inputs['Density'])
    flame = tree.nodes.new('ShaderNodeAttribute')
    flame.attribute_name = 'flame'
    fine = ramp(tree, noise.outputs[0], .473, .71)
    heat = multiply(tree, multiply(tree, flame.outputs['Fac'], fine), edge)
    tint = tree.nodes.new('ShaderNodeValToRGB')
    colours = tint.color_ramp.elements
    colours[0].color = (.048, .002, .0001, 1)
    colours.new(.175).color = (1., .143, .003, 1)
    colours.new(.38).color = (1., .33, .017, 1)
    colours[3].color = (1., .68, .22, 1)
    tree.links.new(heat, tint.inputs[0])
    tree.links.new(tint.outputs[0], vol.inputs['Emission Color'])
    strength = tree.nodes.new('ShaderNodeValue')
    tree.links.new(multiply(tree, heat, strength.outputs[0]), vol.inputs['Emission Strength'])

    def pose(f, later):
        obj.hide_render = f < START or later
        offset.inputs[1].default_value = (.012*f, .004*f, -.075*f)
        noise.inputs['W'].default_value = .033*f
        strength.outputs[0].default_value = 7.+27.*smooth(f, IGNITE+2, IGNITE+56)
    return pose


def column(sc, cache):
    grid = bpy.data.volumes.new('Rising column')
    grid.filepath = str(cache/'fluid_data_0001.vdb')
    grid.is_sequence = True
    grid.frame_start = TAIL_START
    grid.frame_duration = TAIL_COUNT
    grid.render.step_size = .109
    obj = bpy.data.objects.new('Upper smoke', grid)
    sc.collection.objects.link(obj)
    corner = tuple(p-s/2+TAIL_STEP/2 for p, s in zip(TAIL_CENTRE, TAIL_SIZE, strict=True))
    obj.matrix_world = BASE @ Matrix.Translation(corner)
    mat = bpy.data.materials.new('Roof smoke')
    mat.use_nodes = True
    grid.materials.append(mat)
    tree = mat.node_tree
    tree.nodes.remove(tree.nodes['Principled BSDF'])
    vol = tree.nodes.new('ShaderNodeVolumePrincipled')
    tree.links.new(vol.outputs[0], tree.nodes['Material Output'].inputs['Volume'])
    vol.inputs['Color'].default_value = (.145, .13, .119, 1.)
    vol.inputs['Anisotropy'].default_value = .08
    tex = tree.nodes.new('ShaderNodeTexCoord').outputs['Object']
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tex, split.inputs[0])
    fade = ramp(tree, split.outputs[2], 1., 1.85)
    fade = multiply(tree, fade, ramp(tree, split.outputs[2], 14.9, 8.3))
    for i in (0, 1):
        fade = multiply(tree, fade, ramp(tree, split.outputs[i], .66, 2.6))
        fade = multiply(tree, fade, ramp(tree, split.outputs[i], TAIL_SIZE[i]-.47, TAIL_SIZE[i]-2.29))
    offset = tree.nodes.new('ShaderNodeVectorMath')
    offset.operation = 'ADD'
    tree.links.new(tex, offset.inputs[0])
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.54
    noise.inputs['Detail'].default_value = 4.2
    noise.inputs['Roughness'].default_value = .64
    tree.links.new(offset.outputs[0], noise.inputs['Vector'])
    breakup = ramp(tree, noise.outputs[0], .255, .63)
    strength = tree.nodes.new('ShaderNodeValue')
    tree.links.new(multiply(tree, multiply(tree, fade, breakup), strength.outputs[0]), vol.inputs['Density'])

    def pose(f, later):
        obj.hide_render = f < TAIL_START or later
        strength.outputs[0].default_value = 6.7*smooth(f, TAIL_START, TAIL_START+35)
        offset.inputs[1].default_value = (.031*f, -.012*f, -.092*f)
    return pose


def scorch(scene):
    # Copy only the materials on this truck. All other vehicles must keep
    # their own paint and the detached door must cool where it lands.
    controls = []
    for obj in scene.objects:
        if not obj.name.startswith(('Break crushed', 'Axle 3', 'Cargo cover')):
            continue
        for slot in obj.material_slots:
            if not slot.material or not slot.material.use_nodes:
                continue
            mat = slot.material.copy()
            slot.material = mat
            tree = mat.node_tree
            shader = tree.nodes.get('Principled BSDF')
            if shader is None:
                continue
            paint = shader.inputs['Base Color']
            mix = tree.nodes.new('ShaderNodeMixRGB')
            if paint.is_linked:
                tree.links.new(paint.links[0].from_socket, mix.inputs[1])
            else:
                mix.inputs[1].default_value = paint.default_value
            mix.blend_type = 'MULTIPLY'
            position = tree.nodes.new('ShaderNodeNewGeometry').outputs['Position']
            distance = tree.nodes.new('ShaderNodeVectorMath')
            distance.operation = 'DISTANCE'
            tree.links.new(position, distance.inputs[0])
            distance.inputs[1].default_value = BASE @ Vector((2.84, -.61, 2.48))
            noise = tree.nodes.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value = 4.4
            noise.inputs['Detail'].default_value = 5.
            tree.links.new(position, noise.inputs[0])
            grain = tree.nodes.new('ShaderNodeTexNoise')
            grain.inputs['Scale'].default_value = 17.
            grain.inputs['Roughness'].default_value = .68
            tree.links.new(position, grain.inputs['Vector'])
            ash = tree.nodes.new('ShaderNodeValToRGB')
            ash.color_ramp.elements[0].position = .35
            ash.color_ramp.elements[0].color = (.026, .019, .016, 1.)
            ash.color_ramp.elements[1].position = .76
            ash.color_ramp.elements[1].color = (.27, .257, .245, 1.)
            tree.links.new(grain.outputs[0], ash.inputs[0])
            tree.links.new(ash.outputs[0], mix.inputs[2])
            jitter = tree.nodes.new('ShaderNodeMath')
            jitter.operation = 'ADD'
            tree.links.new(distance.outputs['Value'], jitter.inputs[0])
            tree.links.new(noise.outputs[0], jitter.inputs[1])
            edge = ramp(tree, jitter.outputs[0], -1., -2.)
            tree.links.new(edge, mix.inputs[0])
            tree.links.new(mix.outputs[0], paint)
            controls.append(edge.node)
    if not controls:
        raise ValueError('No truck materials to scorch')

    def pose(f):
        extent = 3.27*smooth(f, IGNITE, FINISH+4)
        for edge in controls:
            edge.inputs[1].default_value = extent
            edge.inputs[2].default_value = extent-.94
    return pose


def road(scene, assets):
    # Modulate the actual road material under the cab. This keeps the road
    # normals, shading, and a seamless grade without floating a second plane.
    manifest = json.loads((assets/'cab_fire.json').read_bytes())
    if manifest != json.loads(Path(__file__).with_name('cab_fire.json').read_bytes()):
        raise ValueError('Wrong decal release')
    path = assets/manifest['decal']['file']
    if sha256(path.read_bytes()).hexdigest() != manifest['decal']['sha256']:
        raise ValueError('Check the local road mask')
    image = bpy.data.images.load(str(path))
    image.alpha_mode = 'CHANNEL_PACKED'
    image.colorspace_settings.name = 'Non-Color'
    guide = bpy.data.objects.new('Road stain pivot', None)
    scene.collection.objects.link(guide)
    guide.matrix_world = BASE @ Matrix.Translation(Vector((ROAD[0], ROAD[1], 0.)))
    street = scene.objects['SM_ValeStreet']
    controls = []
    for slot in street.material_slots:
        if not slot.material or not slot.material.use_nodes:
            continue
        mat = slot.material.copy()
        slot.material = mat
        t = mat.node_tree
        shader = t.nodes.get('Principled BSDF')
        if shader is None:
            continue
        coord = t.nodes.new('ShaderNodeTexCoord')
        coord.object = guide
        shift = t.nodes.new('ShaderNodeVectorMath')
        shift.operation = 'MULTIPLY_ADD'
        t.links.new(coord.outputs['Object'], shift.inputs[0])
        shift.inputs[2].default_value = (.5, .5, 0)
        tex = t.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.extension = 'CLIP'
        t.links.new(shift.outputs[0], tex.inputs['Vector'])
        channels = t.nodes.new('ShaderNodeSeparateColor')
        t.links.new(tex.outputs['Color'], channels.inputs[0])
        wet = t.nodes.new('ShaderNodeValue')
        char = t.nodes.new('ShaderNodeValue')
        liquid = multiply(t, channels.outputs[0], wet.outputs[0])
        soot = multiply(t, channels.outputs[1], char.outputs[0])
        union = t.nodes.new('ShaderNodeMath')
        union.operation = 'MAXIMUM'
        t.links.new(soot, union.inputs[0])
        t.links.new(liquid, union.inputs[1])
        for key, factor, new in [('Base Color', union.outputs[0], (.009, .008, .006, 1)),
                                 ('Roughness', liquid, (.095, .095, .095, 1))]:
            old = shader.inputs[key]
            mix = t.nodes.new('ShaderNodeMixRGB')
            t.links.new(factor, mix.inputs[0])
            if old.is_linked:
                t.links.new(old.links[0].from_socket, mix.inputs[1])
            else:
                value = old.default_value
                mix.inputs[1].default_value = (value, value, value, 1) if key == 'Roughness' else value
            mix.inputs[2].default_value = new
            t.links.new(mix.outputs[0], old)
        controls.append((shift, wet, char))
    if not controls:
        raise ValueError('No road material for the stain')

    def pose(f, later):
        for shift, wet, char in controls:
            scale = 1./(SPAN*(.015+.985*smooth(f, 83, 163)))
            shift.inputs[1].default_value = (scale, scale, 1)
            wet.outputs[0].default_value = smooth(f, 83, 104)*(.23 if later else .9)
            char.outputs[0].default_value = smooth(f, REACH_ROAD, FINISH)
    return pose


def spatter(sc):
    # Small embers are cosmetic. They cool independently of the road cue.
    debris = []
    for i in range(15):
        start = 96+int(5.6*i)
        v = Vector((.49*sin(3.68*i)-.92, -.65+.46*cos(1.19*i), .5+.29*cos(1.64*i)))
        obj = sphere(sc, 1)
        mat = bpy.data.materials.new('Cooling')
        mat.use_nodes = True
        shader = mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value = (.027, .016, .009, 1.)
        shader.inputs['Emission Color'].default_value = (1., .093, .002, 1.)
        obj.data.materials.append(mat)
        obj.scale = (.014, .016, .025+.014*sin(i))
        p = Vector((2.61+.25*sin(.3*i), -1.36, 2.05+.27*sin(i)))
        fall = (v.z+(v.z*v.z+19.62*(p.z-.024))**.5)/9.81
        debris.append((obj, start, p, v, fall, shader.inputs['Emission Strength']))

    def pose(f, later, height):
        for obj, start, p, v, fall, glow in debris:
            age = (f-start)/FPS
            obj.hide_render = age < 0 or age > 1.35 or height > 40 or later
            if obj.hide_render:
                continue
            t = min(age, fall)
            bounce = max(0., age-fall)
            point = p+v*t+Vector((0, 0, -4.905*t*t))
            point.z += max(0., 1.17*bounce-4.905*bounce**2)
            obj.location = BASE @ point
            obj.rotation_euler = (7*t, 3*t, 11*t)
            glow.default_value = 24*(1.-smooth(age, .52, 1.29))
    return pose


def rig(court, root, height, region, drive=None):
    sc, body = stage(court, drive)
    # Close inspection and the central tiles only need nearby dressing.
    # Preserve the full scene in all full-frame game-height stills.
    if height == 0 or region:
        far = [o for o in sc.objects if o.type == 'MESH' and o.parent is None
               and (o.matrix_world.translation-BASE.translation).length > 90
               and o.matrix_world.translation.length > 35 and max(o.dimensions) < 40]
        bpy.data.batch_remove(far)
    # The map's screen-space mist pass paints volume samples pale grey,
    # even beside the camera. Render the physically shaded volume directly.
    sc.render.use_compositing = False
    sc.frame_end = FINISH
    sc.cycles.volume_step_rate = 1.52
    sc.cycles.volume_max_steps = 220
    sc.cycles.samples = 10
    sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if height else (1280, 720)
    gas = plume(sc, root/'Solve/data')
    tail = column(sc, root/'Tail/data')
    char = scorch(sc)
    stain = road(sc, root/'Assets')
    flecks = spatter(sc)
    bulbs = []
    for p, radius, tint in zip(LAMPS, (.48, .55, .27),
                               ((1, .21, .036), (1, .34, .061), (1, .22, .025)), strict=True):
        lamp = bpy.data.lights.new('Cab glow', 'POINT')
        lamp.shadow_soft_size = radius
        lamp.color = tint
        obj = bpy.data.objects.new('Cab glow', lamp)
        sc.collection.objects.link(obj)
        obj.location = BASE @ Vector(p)
        bulbs.append(lamp)

    def pose(f, later=False):
        if drive is None or (drive.broken and f >= START):
            sc.frame_set(f)
        body(f if drive else min(f, END), height)
        if not height and f > END and not later:
            # Hold the comparison camera until the cold film finishes.
            # Then reveal the opening from a second angle.
            t = smooth(f, END, FINISH)
            delta = Vector((4.02+2.2*t, -11.6+4.80*t, 6.76-3.26*t))
            target = BASE @ Vector((1.51+.83*t, -2.04+1.02*t, 1.13+.81*t))
            cam = sc.camera
            cam.location = BASE @ delta
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
        if drive is not None and not drive.broken:
            # Keep all combustion layers in their unlit state for a survivor.
            f = START-1
        gas(f, later)
        tail(f, later)
        char(f)
        stain(f, later)
        flecks(f, later, height)
        for lamp, power in zip(bulbs, lights(f), strict=True):
            lamp.energy = 0 if later else power
    return sc, pose


def render(court, root, dest, height, frames, region=False):
    if height not in (0, 40, 150) or (region and not height):
        raise ValueError(height)
    for f in frames:
        if not 1 <= f <= FINISH+1:
            raise ValueError(f)
        path = root/'Solve/data'/f'fluid_data_{max(1, f-START+1):04}.vdb'
        if f <= FINISH and not path.is_file():
            raise ValueError('Missing '+str(path))
        if TAIL_START <= f <= FINISH:
            tail = root/'Tail/data'/f'fluid_data_{f-TAIL_START+1:04}.vdb'
            if not tail.is_file():
                raise ValueError('Missing '+str(tail))
    sc, pose = rig(court, root, height, region)
    if region:
        # Cache the static outer village once at this fixed camera. Render the
        # truck, its debris field, road lighting and plume in 3D every frame.
        x, y, w, h = RECT[height]
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x+.25)/1920, (x+w+.25)/1920
        r.border_min_y, r.border_max_y = (1080-y-h+.25)/1080, (1080-y+.25)/1080
        sc.cycles.samples = 7
    dest.mkdir(parents=True, exist_ok=False)
    for f in frames:
        pose(min(f, FINISH), f == FINISH+1)
        sc.render.filepath = str(dest/f'{f:04}.png')
        bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == '__main__':
    c, r, d, h, *selected = sys.argv[sys.argv.index('--')+1:]
    crop = selected[:1] == ['region']
    if crop:
        selected = selected[1:]
    render(Path(c).resolve(), Path(r).resolve(), Path(d).resolve(), int(h),
           [int(f) for f in selected] or range(1, FINISH+(1 if crop else 2)), crop)
