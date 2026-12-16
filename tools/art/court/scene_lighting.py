"""Render matched unlit and firelit Cycles passes of the actual local art assets."""
import json
from random import Random
from pathlib import Path
import sys

import bpy
from mathutils import Vector

# Local rig coordinates in metres. The two light passes use the same pose and seed.
VEHICLES = {
    'pickup': ('dsa_pickup', (7, -14, 3.1), (1.62, -.77, 1.26)),
    'truck': ('adc_logistics', (9, -17, 4.6), (-1.76, -1.14, 2.02)),
    'armour': ('adc_mbt', (8, -17, 4.2), (-.78, -.40, 2.7)),
}


def roadside(scene, court, name):
    """Set the preview on a wooded verge using the Vale mesh library."""
    for obj in scene.objects:
        if obj.name.startswith('Crew |'):
            obj.hide_render = True
    rng = Random(916+len(name))
    plants = ('Autumn crown', 'Thorn and hazel', 'Scots pine')
    with bpy.data.libraries.load(str(court/'Organic/ValeOrganic.blend')) as (src, dst):
        dst.meshes = [key for key in src.meshes if key.startswith(plants)]
    for kind, count, depth, size in zip(plants, (45, 110, 33), (12, 6, 17), (8, 1.65, 12)):
        stock = [mesh for mesh in dst.meshes if mesh.name.startswith(kind)]
        for _ in range(count):
            mesh = rng.choice(stock)
            obj = bpy.data.objects.new('Roadside', mesh)
            scene.collection.objects.link(obj)
            z = [v.co.z for v in mesh.vertices]
            scale = rng.uniform(.64, 1.22)*size/(max(z)-min(z))
            obj.scale = (scale,)*3
            obj.location = (rng.uniform(-29, 10), rng.uniform(depth, depth+5), -min(z)*scale-.12)
            obj.rotation_euler.z = rng.uniform(0, 6.28)
    for i in range(6):
        grass = scene.objects['Wayside'].copy()
        grass.location = (-4, 4.5+i*.85, 0)
        grass.scale.z *= rng.uniform(1.2, 2.4)
        scene.collection.objects.link(grass)


def setup(court, name, farm):
    if name == 'cottage':
        sys.path[:0] = [str(Path(__file__).resolve().parent), str(farm)]
        from vale_farmsteads_proof import replace
        from vale_changes_render import finish
        root = court/'Organic'
        bpy.ops.wm.open_mainfile(filepath=str(root/'ValeOrganic.blend'), use_scripts=False)
        replace(root/'Farmsteads')
        finish(root)
        scene = bpy.context.scene
        obj = scene.objects['west_4']
        origin = obj.matrix_world.translation.copy()
        offset = Vector((-17, -12, 7.5))
        source = Vector((-4.52, 0, 4.1))
        scene.world.mist_settings.start = 45
        scene.world.mist_settings.depth = 260
    else:
        key, offset, source = VEHICLES[name]
        model = court/'Field/Motorpool/Yard'/(key+'.blend')
        bpy.ops.wm.open_mainfile(filepath=str(model), use_scripts=False)
        scene = bpy.context.scene
        origin = Vector((0, 0, 0))
        roadside(scene, court, name)
    target = Vector((0, 0, dict(cottage=3.5, pickup=1.58, truck=2.36, armour=2.20)[name]))
    cam = scene.camera
    cam.location = origin+Vector(offset)
    cam.rotation_euler = (target-Vector(offset)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'PERSP'
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.lens = dict(cottage=41, pickup=57, truck=45, armour=45)[name]
    cam.data.clip_end = 3000
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = None
    cam.data.dof.focus_distance = (Vector(offset)-target).length
    cam.data.dof.aperture_fstop = 2.8
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.seed = 916
    scene.cycles.use_animated_seed = False
    scene.cycles.use_denoising = True
    scene.view_settings.exposure -= 1.05
    bpy.context.view_layer.update()
    transform = cam.matrix_world.inverted()
    transform.translation = transform @ origin
    return scene, origin, Vector(source), dict(camera=[list(row) for row in transform],
                                               focal=1280*cam.data.lens/36, source=list(source))


def render(court, farm, dest, name):
    folder = dest/name
    folder.mkdir(parents=True, exist_ok=False)
    scene, origin, source, meta = setup(court, name, farm)
    (folder/'pose.json').write_text(json.dumps(meta, indent=2)+'\n')
    lamp = bpy.data.lights.new('Spill', 'POINT')
    lamp.color = (1, .22, .034)
    lamp.shadow_soft_size = .54
    obj = bpy.data.objects.new('Bounce', lamp)
    spill = (-.68, 0, .49) if name == 'cottage' else (0, -.57, .53)
    obj.location = origin+source+Vector(spill)
    scene.collection.objects.link(obj)
    for label, energy in [('base', 0), ('lit', 4900 if name == 'cottage' else 2300)]:
        lamp.energy = energy
        scene.render.filepath = str(folder/(label+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    root, scripts, out, *names = sys.argv[sys.argv.index('--')+1:]
    if set(names)-{*VEHICLES, 'cottage'} or len(names) != len(set(names)):
        raise ValueError('Expected unique scene names')
    for shot in names or [*VEHICLES, 'cottage']:
        render(Path(root).resolve(), Path(scripts).resolve(), Path(out).resolve(), shot)
