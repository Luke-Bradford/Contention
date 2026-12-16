"""Bake a private, non-looping 3D gas cache for the torn cargo cover."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from truck_timing import DOMAIN, END, FPS, LAND, RESOLUTION, SPAN, sources


def bake(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_end = END
    bpy.ops.mesh.primitive_cube_add(size=SPAN, location=DOMAIN)
    box = bpy.context.object
    md = box.modifiers.new('Truck volume', 'FLUID')
    md.fluid_type = 'DOMAIN'
    bpy.context.view_layer.update()
    gas = md.domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = RESOLUTION
    gas.time_scale = .84
    gas.timesteps_max = 4
    gas.vorticity = .68
    gas.alpha = -.004
    gas.beta = .95
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 46
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = .83
    gas.flame_vorticity = .64
    gas.flame_smoke = .63
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(folder)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, END
    for i, (pos, rad, first, last, fuel, density) in enumerate(sources()):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=pos)
        obj = bpy.context.object
        obj.hide_render = True
        flow = obj.modifiers.new('Source', 'FLUID')
        flow.fluid_type = 'FLOW'
        bpy.context.view_layer.update()
        f = flow.flow_settings
        f.flow_type = 'BOTH' if fuel else 'SMOKE'
        f.flow_behavior = 'INFLOW'
        f.surface_distance = .55
        f.volume_density = 1.
        f.density = density
        f.temperature = 1.15 if fuel else .49
        f.fuel_amount = fuel
        f.use_initial_velocity = True
        f.velocity_normal = 2.5 if i == 0 else .21
        f.velocity_coord = (.58, -.22, 1.46 if first < LAND else .7)
        for frame, on in ((1, False), (first, True), (last+1, False)):
            f.use_inflow = on
            f.keyframe_insert(data_path='use_inflow', frame=frame)
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    box.select_set(True)
    bpy.context.view_layer.objects.active = box
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'gas.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Gas bake failed')
    print('Gas ready', folder, flush=True)


if __name__ == '__main__':
    bake(Path(sys.argv[sys.argv.index('--')+1]).resolve())
