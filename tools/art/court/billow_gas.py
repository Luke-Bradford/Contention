"""CPU smoke cache for the lingering cloud after an HE burst. Run in Blender."""
import math
from pathlib import Path
import sys

# Off-centre pressure lobes. Metres in the ten-metre fluid domain.
# x, y, height, radius, radial and upward speed, heat, last feed frame.
SOURCES = (
    (-.12, -.09, .82, .71,  .38, 5.7, 1.05, 13),
    (-.53,  .21, .86, .45, 1.76, 4.5,  .88,  8),
    ( .49, -.39, .61, .52, 2.38, 3.6,  .78, 10),
    (-.84, -.33, .80, .37, 2.46, 2.4,  .81,  6),
    ( .31,  .67, .90, .44, 1.28, 5.3,  .96,  8),
    ( .94,  .23, .62, .35, 2.87, 1.7,  .44,  5),
    (-.26, -.65, .63, .42, 1.78, 3.7,  .58, 11),
    (-.94,  .12, .47, .28, 1.92, 1.4,  .38,  8),
    ( .21,  .13, .31, .28,  .31, 2.3,  .49, 17),
)
SCALE = 1.55
FPS = 30
RES = 224
LAST = 80


def bake(out):
    import bpy

    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.render.fps = FPS
    scene.frame_end = LAST
    bpy.ops.mesh.primitive_cube_add(size=10, location=(0, 0, 5))
    domain = bpy.context.object
    domain.name = 'After blast'
    fluid = domain.modifiers.new('Gas', 'FLUID')
    fluid.fluid_type = 'DOMAIN'
    bpy.context.view_layer.update()
    gas = fluid.domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = RES
    gas.time_scale = SCALE
    gas.timesteps_max = 6
    gas.vorticity = .55
    gas.alpha = -.004
    gas.beta = 1.
    gas.use_dissolve_smoke = True
    gas.use_dissolve_smoke_log = True
    gas.dissolve_speed = 56
    gas.use_collision_border_bottom = True
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(out)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start = 1
    gas.cache_frame_end = LAST
    domain.display_type = 'WIRE'

    for x, y, z, radius, radial, rise, heat, stop in SOURCES:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=(x, y, z))
        jet = bpy.context.object
        mod = jet.modifiers.new('Impulse', 'FLUID')
        mod.fluid_type = 'FLOW'
        bpy.context.view_layer.update()
        flow = mod.flow_settings
        flow.flow_type = 'SMOKE'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .5
        flow.volume_density = 1.
        flow.density = min(1., .35+.71*heat)
        flow.temperature = heat
        flow.use_initial_velocity = True
        flow.velocity_normal = .7*radial
        speed = radial/math.hypot(x, y)
        flow.velocity_coord = (x*speed, y*speed, rise)
        flow.use_inflow = True
        flow.keyframe_insert(data_path='use_inflow', frame=stop)
        flow.use_inflow = False
        flow.keyframe_insert(data_path='use_inflow', frame=stop+1)
        jet.hide_render = True
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'gas.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Blender gas bake stopped')
    for index in range(1, LAST+1):
        if not (out/'data'/f'fluid_data_{index:04}.vdb').is_file():
            raise RuntimeError(f'Missing gas at {index}')


if __name__ == '__main__':
    folder, = sys.argv[sys.argv.index('--')+1:]
    bake(Path(folder).resolve())
