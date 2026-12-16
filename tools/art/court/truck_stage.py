"""One damage study on the Motorpool cargo body. All alterations stay in memory."""
from math import cos, exp, sin, pi
from pathlib import Path
from random import Random
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_lighting import setup
from truck_timing import (CONTACT, COVER_FRAMES, DOMAIN, END, FALL, FPS, IGNITION, LAND,
                          POINT, RESOLUTION, SPAN, SPOT, arc, fragment, smooth, spring)


def surface(name, colour, glow=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*colour, 1)
    bs.inputs['Roughness'].default_value = .86
    if glow:
        bs.inputs['Emission Color'].default_value = (*colour, 1)
        bs.inputs['Emission Strength'].default_value = glow
    return m


def piece(name, vertices, faces, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def box(name, pos, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    ob = bpy.context.object
    ob.scale = size
    ob.data.materials.append(mat)
    ob.name = name
    return ob


def light(pos, power, radius, tint):
    data = bpy.data.lights.new('Contact light', 'POINT')
    data.color = tint
    data.energy = power
    data.shadow_soft_size = radius
    ob = bpy.data.objects.new('Spill', data)
    ob.location = pos
    bpy.context.scene.collection.objects.link(ob)
    return data


def volume(data):
    file = data/'fluid_data_0001.vdb'
    bpy.ops.object.volume_import(filepath=str(file))
    obj = bpy.context.object
    obj.location = tuple(v-SPAN/2+SPAN/(2*RESOLUTION) for v in DOMAIN)
    obj.data.is_sequence = True
    obj.data.frame_duration = END
    obj.data.frame_start = 1
    obj.data.render.step_size = .045
    mat = bpy.data.materials.new('Oil smoke and flames')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.remove(tree.nodes['Principled BSDF'])
    vol = tree.nodes.new('ShaderNodeVolumePrincipled')
    tree.links.new(vol.outputs['Volume'], tree.nodes['Material Output'].inputs['Volume'])
    vol.inputs['Color'].default_value = (.13, .119, .105, 1)
    vol.inputs['Anisotropy'].default_value = .17
    vol.inputs['Density'].default_value = 6.7
    flame = tree.nodes.new('ShaderNodeAttribute')
    flame.attribute_name = 'flame'
    heat = tree.nodes.new('ShaderNodeMath')
    heat.operation = 'MULTIPLY'
    # Carry smaller eddies upwards through the 3D flame field at voxel boundaries.
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = 4.9
    noise.inputs['Detail'].default_value = 4.2
    noise.inputs['Roughness'].default_value = .66
    noise.inputs['Distortion'].default_value = .3
    point = tree.nodes.new('ShaderNodeNewGeometry')
    shift = tree.nodes.new('ShaderNodeVectorMath')
    shift.operation = 'ADD'
    tree.links.new(point.outputs['Position'], shift.inputs[0])
    tree.links.new(shift.outputs[0], noise.inputs['Vector'])
    mask = tree.nodes.new('ShaderNodeMapRange')
    tree.links.new(noise.outputs[0], mask.inputs['Value'])
    mask.inputs['From Min'].default_value = .425
    mask.inputs['From Max'].default_value = .69
    detail = tree.nodes.new('ShaderNodeMath')
    detail.operation = 'MULTIPLY'
    tree.links.new(flame.outputs['Fac'], detail.inputs[0])
    tree.links.new(mask.outputs[0], detail.inputs[1])
    tree.links.new(detail.outputs[0], heat.inputs[0])
    heat.inputs[1].default_value = 22
    tree.links.new(heat.outputs[0], vol.inputs['Emission Strength'])
    tint = tree.nodes.new('ShaderNodeValToRGB')
    tree.links.new(detail.outputs[0], tint.inputs[0])
    ramp = tint.color_ramp
    ramp.elements[0].color = (.06, .001, .0001, 1)
    ramp.elements.new(.18).color = (1, .069, .002, 1)
    ramp.elements.new(.45).color = (1, .27, .011, 1)
    ramp.elements[3].color = (1, .64, .17, 1)
    tree.links.new(tint.outputs[0], vol.inputs['Emission Color'])
    obj.data.materials.append(mat)
    return obj, shift, noise


def torn_cover(original, extent, burnt):
    obj = original.copy()
    obj.data = original.data.copy()
    bpy.context.scene.collection.objects.link(obj)
    obj.name = 'Torn canvas '+str(extent)
    obj.data.materials.append(burnt)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # The curved side has a few very tall quads. Split those rows before tearing.
    edges = [edge for edge in bm.edges if edge.calc_length() > .19 and
             all(v.co.y < -.38 for v in edge.verts) and
             any('canvas' in obj.data.materials[f.material_index].name.lower() for f in edge.link_faces)]
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=5, use_grid_fill=True)
    remove = []
    for face in bm.faces:
        x, y, z = face.calc_center_median()
        r = ((x+1.74)**2+(.85*(y+1.29))**2+(z-2.55)**2)**.5
        limit = extent+.083*sin(18*x+6*y)+.063*cos(29*z-9*x)+.054*sin(67*x+33*z)
        if r < limit:
            remove.append(face)
        elif r < limit+.16+.14*extent:
            face.material_index = len(obj.data.materials)-1
    bmesh.ops.delete(bm, geom=remove, context='FACES')
    for vert in bm.verts:
        x, y, z = vert.co
        r = ((x+1.74)**2+(.85*(y+1.29))**2+(z-2.55)**2)**.5
        strength = max(0, 1-abs(r-extent)*2.4)
        vert.co.y -= strength*(.158+.103*sin(x*17+4*z))
        vert.co.z -= strength*(.12+.12*cos(9*x+z*3))
        vert.co.x += strength*.067*sin(32*z+2*x)
        vert.co.z -= .21*extent*exp(-((x+1.7)**2)*.75)*max(0., z-2.3)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def plume():
    """One short-lived, turbulent volume at the torn opening."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1.)
    cloud = bpy.context.object
    mat = bpy.data.materials.new('Impact dust')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.remove(tree.nodes['Principled BSDF'])
    vol = tree.nodes.new('ShaderNodeVolumePrincipled')
    tree.links.new(vol.outputs[0], tree.nodes['Material Output'].inputs['Volume'])
    vol.inputs['Color'].default_value = (.46, .38, .29, 1)
    vol.inputs['Density Attribute'].default_value = ''
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.1
    noise.inputs['Detail'].default_value = 5
    contrast = tree.nodes.new('ShaderNodeMapRange')
    tree.links.new(noise.outputs[0], contrast.inputs[0])
    contrast.inputs[1].default_value, contrast.inputs[2].default_value = .45, .72
    coord = tree.nodes.new('ShaderNodeTexCoord')
    dist = tree.nodes.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    dist.inputs[1].default_value = (.5, .5, .5)
    tree.links.new(coord.outputs['Generated'], dist.inputs[0])
    falloff = tree.nodes.new('ShaderNodeMapRange')
    falloff.inputs[1].default_value, falloff.inputs[2].default_value = .5, .19
    tree.links.new(dist.outputs['Value'], falloff.inputs[0])
    mult = tree.nodes.new('ShaderNodeMath')
    mult.operation = 'MULTIPLY'
    tree.links.new(contrast.outputs[0], mult.inputs[0])
    tree.links.new(falloff.outputs[0], mult.inputs[1])
    fade = tree.nodes.new('ShaderNodeMath')
    fade.operation = 'MULTIPLY'
    tree.links.new(mult.outputs[0], fade.inputs[0])
    tree.links.new(fade.outputs[0], vol.inputs['Density'])
    cloud.data.materials.append(mat)
    return cloud, fade.inputs[1]


def scorch(side):
    controls = []
    for slot in side.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        tree = m.node_tree
        shader = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if shader is None:
            continue
        base = shader.inputs['Base Color']
        mix = tree.nodes.new('ShaderNodeMixRGB')
        if base.is_linked:
            tree.links.new(base.links[0].from_socket, mix.inputs[1])
        else:
            mix.inputs[1].default_value = base.default_value
        mix.inputs[2].default_value = (.009, .006, .003, 1)
        tree.links.new(mix.outputs[0], base)
        point = tree.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        dist = tree.nodes.new('ShaderNodeVectorMath')
        dist.operation = 'DISTANCE'
        tree.links.new(point, dist.inputs[0])
        dist.inputs[1].default_value = POINT
        noise = tree.nodes.new('ShaderNodeTexNoise')
        tree.links.new(point, noise.inputs[0])
        n = tree.nodes.new('ShaderNodeMath')
        n.operation = 'ADD'
        tree.links.new(noise.outputs[0], n.inputs[0])
        tree.links.new(dist.outputs['Value'], n.inputs[1])
        burn = tree.nodes.new('ShaderNodeMapRange')
        tree.links.new(n.outputs[0], burn.inputs[0])
        tree.links.new(burn.outputs[0], mix.inputs[0])
        controls.append(burn)
    return controls


def body(scene):
    canvas = scene.objects['Cargo cover']
    iron = surface('Bare hoops', (.07, .055, .041))
    ash = surface('Blistered edges', (.019, .012, .008))
    boards = surface('Load', (.104, .066, .031))
    cover = [canvas]+[torn_cover(canvas, r, ash) for r in (.58, .84, 1.18, 1.61, 2.06)]
    parts = [next(ob for ob in scene.objects if ob.name.startswith('Hauler | Formed')), *cover]
    for x in (-3.8, -2.79, -1.68, -.53, .51):
        bow = box('Roof bow', (x, 0, 3.075), (.046, 1.99, .056), iron)
        bow.rotation_euler.y = .13 if x < -1 else 0
        parts.append(bow)
        for s in (-1, 1):
            ob = box('Side bow', (x, s*1.025, 2.56), (.05, .055, 1.09), iron)
            ob.rotation_euler.x = s*.095
            parts.append(ob)
    for x in (-3.27, -2.21, -1.13, -.05):
        parts.append(box('Crate', (x, .13, 2.14), (.88, 1.43, .47), boards))
        for dx in (-.36, .36):
            parts.append(box('Crate band', (x+dx, .13, 2.14), (.07, 1.46, .5), iron))
    # Change the silhouette of the side rail at contact, leaving the cab and wheels intact.
    side = parts[0]
    side.shape_key_add(name='Intact')
    dent = side.shape_key_add(name='Folded side')
    for point in dent.data:
        x, y, z = point.co
        d = max(0., 1-abs(x+1.76)/1.36)*max(0., min(1., (-y-.78)*3))*smooth(z, 1.32, 2.04)
        point.co.y += .36*d
        point.co.z -= .34*d
    rest = [(o, o.location.copy(), o.rotation_euler.copy()) for o in parts]
    return cover, dent, rest, scorch(side)


def debris():
    rng = Random(916)
    ember = surface('Incandescent fibres', (1, .21, .016), 28)
    flake = surface('Charred fabric', (.035, .02, .009))
    panel = surface('Torn olive cloth', (.16, .113, .067))
    hot = surface('Burning edge', (1, .089, .007), 10)
    pieces = []
    for i in range(102):
        spark = i < 64
        length = rng.uniform(.016, .123) if spark else rng.uniform(.04, .25)
        w = rng.uniform(.003, .013) if spark else .55*length
        pts = [(-length*.6, -w*.39, .01), (length*.54, -w*.52, .006),
               (length*.3, w*.6, .02), (-length*.3, w*.5, .0)]
        mat = ember if spark else (panel if i % 2 else flake)
        ob = piece('Fragment', pts, [(0, 1, 2), (2, 3, 0)], mat)
        start = CONTACT+rng.randint(0, 2)
        velocity = (rng.uniform(-4., 3.), rng.uniform(-5., -.74), rng.uniform(-1.9, 4.))
        pieces.append((ob, start, velocity, rng.uniform(9, 23), spark))
    for i in range(8):
        ob = box('Burning scraps', (0, 0, 0), (.09, .044, .023), hot if i % 2 else flake)
        pieces.append((ob, FALL+i+2, (rng.uniform(-.55, .85), rng.uniform(-1.76, -.7), .06), 8., False))
    scrap = piece('Falling section', [(-.26, -.15, 0), (.33, -.13, 0), (.22, .1, .05),
                  (.1, .13, .016), (-.21, .08, .04)], [(0, 1, 2), (0, 2, 3), (0, 3, 4)], flake)
    seam = box('Hot seam', (0, 0, 0), (.39, .025, .019), hot)
    seam.parent = scrap
    seam.location = (0, -.135, .01)
    return pieces, scrap, seam


def rig(court, data):
    scene, _, _, _ = setup(court, 'truck', None)
    scene.render.fps = FPS
    scene.frame_end = END
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 576
    scene.cycles.samples = 10
    scene.cycles.max_bounces = 3
    scene.cycles.volume_bounces = 0
    scene.cycles.volume_step_rate = .83
    scene.cycles.volume_max_steps = 260
    scene.render.use_persistent_data = True
    prefs = bpy.context.preferences.addons['cycles'].preferences
    devices = prefs.get_devices_for_type('OPTIX')
    if any(d.type == 'OPTIX' for d in devices):
        prefs.compute_device_type = 'OPTIX'
        for d in devices:
            d.use = d.type == 'OPTIX'
        scene.cycles.device = 'GPU'
        scene.cycles.denoiser = 'OPTIX'
    scene.view_settings.exposure += .34
    cover, dent, rest, burn = body(scene)
    cloud, fade = plume()
    pieces, scrap, seam = debris()
    gas, shift, noise = volume(data)
    lights = [light((-1.8, -1.93, 2.71), 0, .7, (1, .48, .18)),
              light((-1.74, -.83, 2.37), 0, .63, (1, .21, .036)),
              light((SPOT[0], SPOT[1], .34), 0, .29, (1, .19, .026))]
    incoming = box('Incoming trace', POINT, (.98, .023, .023), surface('Hot streak', (1, .49, .17), 21))
    ray = Vector((.69, .68, -.23)).normalized()
    incoming.rotation_euler = ray.to_track_quat('X', 'Z').to_euler()
    cam = scene.camera
    cam.data.lens = 48
    cam.data.dof.aperture_fstop = 3.4

    def pose(f, clean=False):
        scene.frame_set(f)
        age = f-CONTACT
        heat = smooth(f, IGNITION, IGNITION+28)
        rock = spring(f)
        for ob, pos, rot in rest:
            ob.location = pos+Vector((.031*rock, .13*rock, -.076*rock-.127*heat))
            ob.rotation_euler = (rot.x-.094*rock+.056*heat, rot.y-.029*rock-.028*heat, rot.z)
            if ob.name.startswith(('Roof bow', 'Side bow')) and abs(pos.x+1.68) < .2:
                buckle = smooth(f, CONTACT-1, CONTACT+3)*.32+smooth(f, FALL, LAND)*.55
                ob.rotation_euler.y -= .52*buckle
                ob.location.z -= buckle*(.96 if ob.name.startswith('Roof') else .44)
                ob.location.x -= buckle*.26
        for node in burn:
            size = smooth(f, CONTACT-1, CONTACT+1)*1.35+smooth(f, IGNITION, END)*1.75
            node.inputs[1].default_value, node.inputs[2].default_value = size, size-1.14
        cloud.hide_render = clean or not 0 <= age <= 31
        cloud.location = Vector(POINT)+Vector((age*.018, -.32-.055*age, age*.024))
        radius = .35+max(0, age)**.58*.38
        cloud.scale = (radius, radius*.92, radius*.81)
        fade.default_value = 8*exp(-max(0, age)*.124)
        dent.value = smooth(f, CONTACT-1, CONTACT+1)
        state = sum(f >= mark for mark in COVER_FRAMES[1:])
        for i, ob in enumerate(cover):
            ob.hide_render = i != state
        for ob, start, velocity, spin, spark in pieces:
            pos, elapsed = arc(f, start, POINT if start < FALL else (-1.29, -1.47, 2.35), velocity)
            ob.hide_render = f < start or (spark and (clean or f-start > spin*.63)) or (clean and start >= FALL)
            ob.location = pos
            ob.rotation_euler = (spin*elapsed*max(0., 1-elapsed), 0, elapsed*spin)
        scrap.hide_render = f < FALL
        seam.hide_render = f < FALL or clean
        scrap.location = fragment(f)
        scrap.rotation_euler = (pi*(1-smooth(f, FALL, LAND))*1.6, 0, .17)
        gas.hide_render = clean or age < 0
        shift.inputs[1].default_value = (-f*.011, 0, -f*.065)
        noise.inputs['W'].default_value = f*.037
        flash = exp(-max(0, age)*.79) if age >= 0 else 0
        flicker = .89+.11*sin(f*.63)+.073*sin(f*.94)
        lights[0].energy = 0 if clean else flash*11800+heat*320*flicker
        lights[1].energy = 0 if clean else heat*1190*flicker
        lights[2].energy = 0 if clean else smooth(f, LAND, LAND+5)*233*flicker
        incoming.hide_render = clean or not -3 <= age < 0
        incoming.location = Vector(POINT)+ray*(age*2.45+1.67)
        t = (f-1)/(END-1)
        cam.location = (7.55-3.4*t, -16.72+.9*t, 4.14-.86*t)
        target = Vector((-.17-.54*t, 0, 2.14+.12*t))
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.dof.focus_distance = (target-cam.location).length
        bpy.context.view_layer.update()
    return scene, pose


def render(court, data, dest, frames):
    if dest.exists():
        raise FileExistsError(dest)
    if any(f < 1 or f > END for f in frames):
        raise ValueError('Frame outside the truck sequence')
    wanted = frames or range(1, END+1)
    if any(not (data/f'fluid_data_{f:04}.vdb').is_file() for f in {1, *wanted}):
        raise ValueError('Incomplete gas cache')
    scene, pose = rig(court, data)
    dest.mkdir(parents=True, exist_ok=False)
    for f in wanted:
        pose(f)
        scene.render.filepath = str(dest/f'{f:04}.png')
        bpy.ops.render.render(write_still=True)
    if not frames:
        for f, key in [(1, 'intact'), (END, 'damaged')]:
            pose(f, True)
            cam = scene.camera
            cam.location = (5.4, -15.82, 3.35)
            cam.rotation_euler = (Vector((-.66, 0, 2.03))-cam.location).to_track_quat('-Z', 'Y').to_euler()
            cam.data.dof.use_dof = False
            scene.cycles.samples = 16
            scene.render.filepath = str(dest/(key+'.webp'))
            scene.render.image_settings.file_format = 'WEBP'
            scene.render.image_settings.quality = 93
            bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    root, cache, destination, *selected = sys.argv[sys.argv.index('--')+1:]
    render(Path(root).resolve(), Path(cache).resolve(), Path(destination).resolve(), list(map(int, selected)))
