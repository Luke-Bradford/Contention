"""Reimport the Vale EDP kit on the staging street. Frames are a damage study only."""
from math import pi
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_stage import BASE, ROT, contact
from combat_export import array_mesh
from junction_stage import sun
from cab_stage import plume, column, road
from cab_effects import LAMPS
from cab_fire import START, FINISH, TAIL_START, lights
from game_camera import config, framing
from vale_break import CUE, COVERS, FPS, LAST, MOVING, checked, sites

TRUCK = Matrix.Translation((0, 0, -.012)) @ BASE @ Matrix.Rotation(-pi/2, 4, 'Z')


def paint(obj, glass):
    mat = bpy.data.materials.new('Painted surface')
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get('Principled BSDF')
    tint = mat.node_tree.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Paint'
    mat.node_tree.links.new(tint.outputs[0], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = .19 if glass else .72
    bs.inputs['Metallic'].default_value = .56 if glass else .14
    if glass:
        bs.inputs['Alpha'].default_value = .38 if obj.name.startswith('chip') else .82
    obj.data.materials[0] = mat


def surface(sc):
    # Grade only this private street pose. The engine needs its own ground query.
    trees = []
    for name in ('SM_ValeStreet', 'Land 360 360'):
        ob = sc.objects[name]
        trees.append(BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices],
                                           [tuple(poly.vertices) for poly in ob.data.polygons]))

    def sample(point):
        probe = Vector((point.x, point.y, TRUCK.translation.z+.65))
        hits = (tree.ray_cast(probe, (0, 0, -1), 2.)[0] for tree in trees)
        return max(hit.z for hit in hits if hit is not None)
    return sample


def fit(obj, ground):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    low = min(pt.z for pt in pts)-TRUCK.translation.z
    if low > .62:
        return
    up = TRUCK.to_3x3().col[2]
    lift = -min(pt.z-ground(pt) for pt in pts)
    flat = min((pt-TRUCK.translation).dot(up) for pt in pts)
    weight = max(0., min(1., (.62-low)/.56))
    obj.matrix_world.translation.z += max(lift, weight*(flat+lift))


def fire(sc, root):
    # Align the earlier ADC volume to the opening of this cab. The smoke,
    # pool and reflected light move together. This is a placement study.
    sc.frame_end = FINISH
    sc.cycles.volume_step_rate = 1.52
    sc.cycles.volume_max_steps = 220
    gas = plume(sc, root/'Solve/data')
    tail = column(sc, root/'Tail/data')
    stain = road(sc, root/'Assets')
    # Register the old lamp in its cab with the new side window.
    old_seat = BASE @ Vector(LAMPS[0])
    delta = TRUCK @ Vector(sites()['fire']['local_m'])-old_seat
    for name in ('Door and windscreen plume', 'Upper smoke', 'Road stain pivot'):
        sc.objects[name].location += delta
    lamps = []
    for loc, radius in zip(LAMPS, (.48, .55, .27), strict=True):
        bulb = bpy.data.lights.new('Cab glow', 'POINT')
        bulb.shadow_soft_size = radius
        bulb.color = (1., .26, .044)
        ob = bpy.data.objects.new('Cab glow', bulb)
        sc.collection.objects.link(ob)
        ob.location = BASE @ Vector(loc)+delta
        lamps.append(bulb)

    def update(frame):
        cold = frame == LAST
        f = FINISH if cold else START+round((frame-CUE['door'])*24/FPS)
        if not cold:
            for sub, start in (('Solve', START), ('Tail', TAIL_START)):
                path = root/sub/'data'/f'fluid_data_{f-start+1:04}.vdb'
                if f >= start and not path.is_file():
                    raise FileNotFoundError(path)
        sc.frame_set(f)
        gas(f, cold)
        tail(f, cold)
        stain(f, cold)
        for lamp, power in zip(lamps, lights(f), strict=True):
            lamp.energy = 0. if cold else power
    return update


def scene(court, folder, height):
    kit, motion = checked(folder)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    objs = {}
    for key, row in kit['parts'].items():
        if key == ('wheels_far' if height != 150 else 'wheels'):
            continue
        path = folder/(row['name']+'.fbx')
        bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_anim=False)
        ob = sc.objects[row['name']]
        ob.matrix_world = TRUCK
        paint(ob, key == 'pane')
        objs[key] = ob
    if height != 150:
        for key, row in motion['glass'].items():
            parts = [tuple(np.array(row[field]) for field in ('points_m', 'triangles', 'rgb'))]
            ob = array_mesh(key, parts, 'Glass')
            paint(ob, True)
            objs[key] = ob

    # Import in a small scene, then link one complete rig into the village.
    names = {key: ob.name for key, ob in objs.items()}
    with TemporaryDirectory() as tmp:
        rig = str(Path(tmp)/'rig.blend')
        bpy.data.libraries.write(rig, set(objs.values()))
        bpy.ops.wm.open_mainfile(filepath=str(court/'Organic/ValeOrganic.blend'), load_ui=False, use_scripts=False)
        sc = bpy.context.scene
        sun(sc, 'sun')
        sc.world.mist_settings.start = 100
        sc.world.mist_settings.depth = 2290
        sc.render.use_compositing = False
        radius = {0: 58, 40: 148, 150: 330}[height]
        bpy.data.batch_remove([obj for obj in sc.objects if obj.type == 'MESH'
                               and obj.parent is None and obj.matrix_world.translation.length > 35
                               and (obj.matrix_world.translation-TRUCK.translation).length > radius
                               and max(obj.dimensions) < 40])
        with bpy.data.libraries.load(rig) as (_, dst):
            dst.objects = list(names.values())
        objs = dict(zip(names, dst.objects, strict=True))
        for obj in objs.values():
            sc.collection.objects.link(obj)
    ground = surface(sc)
    ignite = fire(sc, court/'Organic/CabFire')
    sc.render.engine = 'CYCLES'
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.fps = FPS
    sc.render.fps_base = 1.
    sc.cycles.use_denoising = True
    sc.cycles.seed = 916
    sc.cycles.samples = 9
    sc.cycles.use_adaptive_sampling = False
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
    print('STAGE', height, sc.cycles.device, len(sc.objects), flush=True)
    cam = sc.camera
    cam.data.dof.use_dof = False
    cam.data.clip_end = 4000
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.type = 'PERSP'
    centre = TRUCK @ Vector((1., -.8, 0.))
    if height:
        bands, _, fov = config()
        back, cam.data.lens, _ = framing(height, bands, fov)
        cam.location = centre+ROT @ Vector((-.8*back, -.6*back, height))
    else:
        centre = TRUCK @ Vector((2., -1.36, .85))
        cam.location = TRUCK @ Vector((11., -7.45, 6.38))
        cam.data.lens = 28.
    cam.rotation_euler = (centre-cam.location).to_track_quat('-Z', 'Y').to_euler()
    # contact() takes points in the earlier street rig's space. The staging
    # light uses the mirror pivot. The binding file pins the outer surface.
    local = BASE.inverted() @ TRUCK
    flashes = (('glass', (1.046, -1.78, 2.49)), ('mirror', kit['parts']['mirror']['bind_m']),
             ('door', (1.17, -2.02, 1.84)))
    strikes = [contact(sc, i, CUE[name], local @ Vector(point))
               for i, (name, point) in enumerate(flashes)]
    sc.view_layers[0].update()

    def pose(frame):
        if not 0 <= frame <= LAST:
            raise ValueError(frame)
        ignite(frame)
        for strike in strikes:
            strike(frame)
        for key in MOVING:
            if key not in objs:
                continue
            # The cold cut at LAST keeps the last settled pose of each loose part.
            row = motion['xyz_wxyz'][key][min(frame, LAST-1)]
            objs[key].matrix_world = TRUCK @ Matrix.Translation(row[:3]) @ Quaternion(row[3:]).to_matrix().to_4x4()
            fit(objs[key], ground)
            if key.startswith('chip'):
                objs[key].hide_render = frame < CUE['glass']
        objs['pane'].hide_render = frame >= CUE['glass']
        objs['body'].hide_render = frame >= CUE['burnt']
        objs['burnt'].hide_render = frame < CUE['burnt']
        cover = 'tilt' if frame < CUE['split'] else 'split' if frame < CUE['spent'] else 'spent'
        for key in COVERS:
            objs[key].hide_render = key != cover
        sc.view_layers[0].update()
    return sc, pose


if __name__ == '__main__':
    root, kit, dest, h, *frames = sys.argv[sys.argv.index('--')+1:]
    out = Path(dest).resolve()
    out.mkdir(parents=True, exist_ok=False)
    scene_data, update = scene(Path(root).resolve(), Path(kit).resolve(), int(h))
    for number in (map(int, frames) if frames else [0, *range(CUE['glass'], LAST+1)]):
        update(number)
        render = scene_data.render
        # At a locked camera, retain the static outskirts from frame zero.
        # Include the shadows, debris, spill, light and smoke in this region.
        if int(h) in (40, 150) and number not in (0, LAST):
            w, height = (928, 864) if int(h) == 40 else (512, 512)
            render.use_border = render.use_crop_to_border = True
            render.border_min_x, render.border_max_x = (960-w/2)/1920, (960+w/2)/1920
            render.border_min_y, render.border_max_y = (540-height/2)/1080, (540+height/2)/1080
        else:
            render.use_border = False
        scene_data.render.filepath = str(out/f'{number:03}.png')
        bpy.ops.render.render(write_still=True)
