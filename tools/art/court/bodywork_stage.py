"""Inspect the bodywork on the Brodek Vale staging street. Never save the source scenes."""
from math import exp, sin
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
import bmesh

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_bake import ROT, build
from bodywork_rules import FPS, END, HIT
from game_camera import config, framing

# Local north-south road grade at the gateway in ValeOrganic.
BASE = Matrix.Translation((514.56, 500., 11.743)) @ ROT @ Matrix.Rotation(-.019, 4, 'X')
BEATS = [(17, (3.13, -1.27, 2.58)), (34, (2.58, -1.33, 1.61)), (50, (2.66, -1.28, 2.84))]


def stage(court, drive=None):
    yard, parts, shards, tracks = build(court)
    fixtures = [o for o in yard.objects if o.name.startswith(('Axle ', 'Cargo cover'))]
    truck = fixtures+list(parts.values())+shards
    rest = {o: o.matrix_world.copy() for o in truck}
    # Append the small rig into the map. Loading a whole second map into
    # the yard is prohibitively slow. Keep only values across open_mainfile.
    fixture_keys = [ob.name for ob in fixtures]
    part_keys = {key: ob.name for key, ob in parts.items()}
    shard_keys = [ob.name for ob in shards]
    static = {ob.name: m for ob, m in rest.items()}
    motion = {ob.name: m for ob, m in tracks.items()}
    with TemporaryDirectory() as folder:
        rig = str(Path(folder)/'rig.blend')
        bpy.data.libraries.write(rig, set(truck), path_remap='ABSOLUTE')
        bpy.ops.wm.open_mainfile(filepath=str(court/'Organic/ValeOrganic.blend'),
                                 load_ui=False, use_scripts=False)
        sc = bpy.context.scene
        keys = list(static)
        with bpy.data.libraries.load(rig) as (src, dst):
            dst.objects = keys.copy()
        objects = dict(zip(keys, dst.objects, strict=True))
        for obj in objects.values():
            sc.collection.objects.link(obj)
    fixtures = [objects[key] for key in fixture_keys]
    shards = [objects[key] for key in shard_keys]
    parts = {key: objects[name] for key, name in part_keys.items()}
    rest = {objects[k]: v for k, v in static.items()}
    tracks = {objects[k]: v for k, v in motion.items()}
    sc.frame_end = END
    sc.render.engine = 'CYCLES'
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.fps = FPS
    sc.render.fps_base = 1.
    sc.cycles.use_denoising = True
    sc.cycles.seed = 916
    sc.cycles.use_animated_seed = False
    sc.cycles.max_bounces = 3
    sc.cycles.volume_bounces = 0
    sc.render.use_persistent_data = True
    prefs = bpy.context.preferences.addons['cycles'].preferences
    devices = prefs.get_devices_for_type('OPTIX')
    if any(d.type == 'OPTIX' for d in devices):
        prefs.compute_device_type = 'OPTIX'
        for device in devices:
            device.use = device.type == 'OPTIX'
        sc.cycles.device = 'GPU'
        sc.cycles.denoiser = 'OPTIX'
    sc.world.mist_settings.start = 100
    sc.world.mist_settings.depth = 2290
    cam = sc.camera
    cam.data.dof.use_dof = False
    cam.data.clip_end = 4000
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.type = 'PERSP'
    broken = drive is None or drive.broken
    beats = BEATS if broken else BEATS[:2]
    def offset(f, released=None):
        return Matrix.Translation((drive.x(f, released) if drive else 0., 0, 0))

    hits = [contact(sc, i, start, offset(start) @ Vector(point))
            for i, (start, point) in enumerate(beats)]

    def pose(f, height):
        parent = BASE @ drive.pose(f) if drive else BASE
        sample = min(END, max(1, f))-1
        kick = sum(a*sin(t*17)*exp(-4.7*t) for a, t in
                   zip((.37, .65, 1.), [max(0., f-start)/FPS for start, _ in beats]))
        sprung = Matrix.Translation((0, .062*kick, -.038*kick)) @ Matrix.Rotation(-.058*kick, 4, 'X')
        for name, obj in parts.items():
            obj.hide_render = ((name == 'glass' and f >= HIT['glass']) or
                               (name == 'frame' and broken and f >= HIT['door']) or
                               (name == 'crushed' and (not broken or f < HIT['door'])))
            if obj in tracks and f >= HIT[name] and (name != 'door' or broken):
                obj.matrix_world = BASE @ offset(f, HIT[name]) @ tracks[obj][sample]
            else:
                obj.matrix_world = parent @ sprung @ rest[obj]
        for obj in fixtures:
            if obj.name.startswith('Cargo'):
                obj.matrix_world = parent @ sprung @ rest[obj]
            else:
                wheel = drive.roll(obj, f) if drive else Matrix.Identity(4)
                obj.matrix_world = parent @ wheel @ rest[obj]
        for obj in shards:
            obj.hide_render = f < HIT['glass'] or height > 40
            obj.matrix_world = BASE @ offset(f, HIT['glass']) @ tracks[obj][sample]
        for hit in hits:
            hit(f)
        if height:
            bands, _, fov = config()
            back, cam.data.lens, _ = framing(height, bands, fov)
            focus = BASE @ Vector((.6, -.85, 0))
            cam.location = focus + ROT @ Vector((.28*back, -.96*back, height))
        else:
            focus = BASE @ Vector((1.51, -2.04, 1.13))
            cam.location = BASE @ Vector((4.02, -11.6, 6.76))
            cam.data.lens = 25.9
        cam.rotation_euler = (focus-cam.location).to_track_quat('-Z', 'Y').to_euler()
    return sc, pose


def sphere(scene, level):
    mesh = bpy.data.meshes.new('Contact')
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=level, radius=1.)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new('Contact', mesh)
    scene.collection.objects.link(obj)
    return obj


def contact(scene, i, start, at):
    """Staging-only impact light, airborne grit and a fading volumetric dust wake."""
    rng = Random(916+i)
    lamp = bpy.data.lights.new('Contact', 'POINT')
    lamp.color = (1., .49, .17)
    lamp.shadow_soft_size = .21
    light = bpy.data.objects.new('Bounce', lamp)
    scene.collection.objects.link(light)
    light.location = BASE @ (at+Vector((0, -.35, .09)))
    mat = bpy.data.materials.new('Bright flake')
    mat.use_nodes = True
    bs = mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Emission Color'].default_value = (1, .43, .12, 1)
    energy = bs.inputs['Emission Strength']
    flakes = []
    for j in range(18):
        v = Vector((rng.uniform(-4, 4), rng.uniform(-6, -1), rng.uniform(-3, 4)))
        o = sphere(scene, 1)
        o.data.materials.append(mat)
        o.scale = (.006, .006, rng.uniform(.018, .09))
        flakes.append((o, v, rng.randrange(2, 7)))
    dust = sphere(scene, 3)
    m = bpy.data.materials.new('Contact dust')
    dust.data.materials.append(m)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.remove(t.nodes['Principled BSDF'])
    vol = t.nodes.new('ShaderNodeVolumeAbsorption')
    glow = t.nodes.new('ShaderNodeEmission')
    add = t.nodes.new('ShaderNodeAddShader')
    t.links.new(vol.outputs[0], add.inputs[0])
    t.links.new(glow.outputs[0], add.inputs[1])
    t.links.new(add.outputs[0], t.nodes['Material Output'].inputs['Volume'])
    vol.inputs['Color'].default_value = (.12, .09, .05, 1)
    glow.inputs['Color'].default_value = (.135, .119, .099, 1)
    noise = t.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.
    noise.inputs['Detail'].default_value = 4.
    tex = t.nodes.new('ShaderNodeTexCoord')
    t.links.new(tex.outputs['Generated'], noise.inputs['Vector'])
    ramp = t.nodes.new('ShaderNodeMapRange')
    ramp.inputs[1].default_value = .45
    ramp.inputs[2].default_value = .73
    t.links.new(noise.outputs[0], ramp.inputs[0])
    edge = t.nodes.new('ShaderNodeVectorMath')
    edge.operation = 'DISTANCE'
    t.links.new(tex.outputs['Generated'], edge.inputs[0])
    edge.inputs[1].default_value = (.5, .5, .5)
    mask = t.nodes.new('ShaderNodeMapRange')
    mask.inputs[1].default_value = .49
    mask.inputs[2].default_value = .15
    t.links.new(edge.outputs['Value'], mask.inputs[0])
    mix = t.nodes.new('ShaderNodeMath')
    mix.operation = 'MULTIPLY'
    t.links.new(mask.outputs[0], mix.inputs[0])
    t.links.new(ramp.outputs[0], mix.inputs[1])
    t.links.new(mix.outputs[0], vol.inputs['Density'])
    t.links.new(mix.outputs[0], glow.inputs['Strength'])

    def move(f):
        age = f-start
        t = max(age, 0)/FPS
        lamp.energy = (1200, 225)[age] if age in (0, 1) else 0
        energy.default_value = 42*exp(-11*t)
        for o, v, end in flakes:
            o.hide_render = not 0 <= age <= end
            o.location = BASE @ (at+v*(t+.012)+Vector((0, 0, -4.9*t*t)))
            o.rotation_euler = (ROT @ (v+Vector((0, 0, -9.8*t)))).to_track_quat('Z', 'Y').to_euler()
        dust.hide_render = not 0 <= age < 30
        dist = 1-exp(-3*t)
        dust.location = BASE @ (at+Vector((-t*.76, -.14-dist*.62, t*.36)))
        r = .28+dist*(1.5+.2*i)
        dust.scale = (r*.78, r, r*.82)
        ramp.inputs[4].default_value = (4.8+2*i)*exp(-4.5*t)
    return move


if __name__ == '__main__':
    court, dest, camera, *frames = sys.argv[sys.argv.index('--')+1:]
    camera = int(camera)
    if camera not in (0, 40, 150):
        raise ValueError(camera)
    sc, pose = stage(Path(court).resolve())
    out = Path(dest).resolve()
    out.mkdir(parents=True, exist_ok=False)
    if not camera:
        # Retain distant ground tiles. Cull only small, faraway dressing in
        # this downward inspection shot, never in the two game-camera proofs.
        far = [o for o in sc.objects if o.type == 'MESH' and o.parent is None
               and (o.matrix_world.translation-BASE.translation).length > 90
               and o.matrix_world.translation.length > 35 and max(o.dimensions) < 40]
        bpy.data.batch_remove(far)
    sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if camera else (1280, 720)
    sc.cycles.samples = 9 if camera else 12
    for number in (map(int, frames) if frames else range(1, END+1)):
        if not 1 <= number <= END:
            raise ValueError(number)
        pose(number, camera)
        sc.render.filepath = str(out/f'{number:04}.png')
        bpy.ops.render.render(write_still=True)
