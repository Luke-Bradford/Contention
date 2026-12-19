"""Blender 5.3 CPU cache for a single wreck ignition. Never loop this event."""
from pathlib import Path
import sys

# Short asymmetric vents. Centre in metres, radius, velocity, fuel, stop frame.
VENTS = (
    ((-.14, -.12, .72), .65, (-.45, -.30, 7.6), 1.64, 8),
    (( .63, -.32, .67), .51, ( 4.7, -2.2, 4.7), 1.19, 6),
    ((-.47,  .63, .71), .54, (-2.3,  3.2, 5.7), 1.36, 5),
    ((-.77, -.15, .56), .45, (-4.8,  .55, 3.4),  .97, 7),
    (( .16,  .59, .53), .37, (  .6,  3.6, 2.8),  .71, 4),
    ((-.24, -.60, .64), .40, (-1.7, -4.4, 3.7), 1.18, 4),
    (( .53,  .19, .76), .43, ( 2.3,  1.7, 6.8), 1.42, 9),
    ((-.29,  .25, .50), .32, (-1.5,  1.1, 4.3), 1.56, 11),
)
RES = 160
LAST = 48
DOMAIN = 12.


def bake(out):
    import bpy

    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.render.fps = 30
    scene.frame_end = LAST
    bpy.ops.mesh.primitive_cube_add(size=DOMAIN, location=(0., 0., DOMAIN*.5))
    box = bpy.context.object
    mod = box.modifiers.new('Gas', 'FLUID')
    mod.fluid_type = 'DOMAIN'
    bpy.context.view_layer.update()
    gas = mod.domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = RES
    gas.time_scale = 1.42
    gas.timesteps_max = 7
    gas.vorticity = .58
    gas.burning_rate = .69
    gas.flame_vorticity = .88
    gas.flame_smoke = .73
    gas.alpha = -.006
    gas.beta = .86
    gas.use_collision_border_bottom = True
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(out)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start = 1
    gas.cache_frame_end = LAST
    for centre, radius, path, fuel, stop in VENTS:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=centre)
        obj = bpy.context.object
        mod = obj.modifiers.new('Vent', 'FLUID')
        mod.fluid_type = 'FLOW'
        bpy.context.view_layer.update()
        flow = mod.flow_settings
        flow.flow_type = 'BOTH'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .55
        flow.volume_density = 1.
        flow.temperature = 1.22
        flow.fuel_amount = fuel
        flow.density = .45
        flow.use_initial_velocity = True
        flow.velocity_normal = 1.9
        flow.velocity_coord = path
        flow.use_inflow = True
        flow.keyframe_insert(data_path='use_inflow', frame=stop)
        flow.use_inflow = False
        flow.keyframe_insert(data_path='use_inflow', frame=stop+1)
        obj.hide_render = True
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    box.select_set(True)
    bpy.context.view_layer.objects.active = box
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'ignition.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Failed ignition bake')
    for i in range(1, LAST+1):
        if not (out/'data'/f'fluid_data_{i:04}.vdb').is_file():
            raise RuntimeError(f'No gas at frame {i}')


if __name__ == '__main__':
    folder, = sys.argv[sys.argv.index('--')+1:]
    bake(Path(folder).resolve())
