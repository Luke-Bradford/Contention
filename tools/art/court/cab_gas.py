"""Bake the cab and road plume together. Run in a fresh Blender process."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cab_fire import CELLS, CENTRE, FPS, FRAMES, PANELS, SIZE, START, inflows


def cube(position, dimensions, rotation):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position, rotation=rotation)
    ob = bpy.context.object
    ob.scale = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return ob


def fluid(ob, mode):
    modifier = ob.modifiers.new(mode, 'FLUID')
    modifier.fluid_type = mode
    bpy.context.view_layer.update()
    return modifier


def bake(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_end = FRAMES
    box = cube(CENTRE, SIZE, (0., 0., 0.))
    gas = fluid(box, 'DOMAIN').domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = CELLS
    gas.time_scale = .95
    gas.timesteps_max = 4
    gas.vorticity = .74
    gas.alpha = -.003
    gas.beta = 1.12
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 55
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = .81
    gas.flame_vorticity = .79
    gas.flame_smoke = .81
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(folder)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, FRAMES
    for spec in PANELS:
        proxy = cube(*spec)
        proxy.hide_render = True
        fluid(proxy, 'EFFECTOR').effector_settings.surface_distance = .01
    for i, (pos, size, first, last, strength, density) in enumerate(inflows()):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=size, location=pos)
        ob = bpy.context.object
        ob.hide_render = True
        flow = fluid(ob, 'FLOW').flow_settings
        flow.flow_type = 'BOTH' if strength else 'SMOKE'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .48
        flow.volume_density = 1.
        flow.density = density
        flow.temperature = 1.14 if strength else .58
        flow.fuel_amount = strength
        flow.use_initial_velocity = True
        flow.velocity_normal = .28
        flow.velocity_coord = (-.34, -.21, .65) if pos[2] < 1 else (
            (.69 if pos[0] > 3.1 else -.49), -.61 if i % 2 else -.46, 1.53)
        for frame, enable in ((1, False), (first-START+1, True), (last-START+2, False)):
            flow.use_inflow = enable
            flow.keyframe_insert(data_path='use_inflow', frame=frame)
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    box.select_set(True)
    bpy.context.view_layer.objects.active = box
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'cab.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Cab volume bake stopped')


if __name__ == '__main__':
    bake(Path(sys.argv[sys.argv.index('--')+1]).resolve())
