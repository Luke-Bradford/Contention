"""Short, decaying muzzle jet. Blender 5.3, +X down the bore, origin at barrel tip."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_gas import cube, fluid

STEP = .09375
SHAPE = (128, 64, 64)
COUNT = 64
FPS = 40


def solve(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_end = COUNT
    domain = cube((4.5, 0., .75), tuple(n*STEP for n in SHAPE))
    gas = fluid(domain, 'DOMAIN').domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = max(SHAPE)
    gas.time_scale = 1.
    gas.timesteps_max = 9
    gas.vorticity = .62
    gas.alpha = -.003
    gas.beta = .68
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(folder)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, COUNT
    # Short central pulse, entrained shoulders, trailing bleed from the barrel.
    for xyz, radius, vel, density, end in [
            ((.22, 0., .0), .235, (35., 0., .4), .78, 6),
            ((.35, -.13, .09), .18, (19., -6., 2.), .41, 4),
            ((.35, .14, -.06), .18, (20., 5., -1.), .45, 5),
            ((.04, 0., .02), .135, (4.2, .3, .62), .19, 11)]:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=xyz)
        flow = fluid(bpy.context.object, 'FLOW').flow_settings
        flow.flow_type = 'SMOKE'
        flow.flow_behavior = 'INFLOW'
        flow.volume_density = 1.
        flow.surface_distance = .52
        flow.density = density
        flow.temperature = 1.2
        flow.use_initial_velocity = True
        flow.velocity_normal = .65
        flow.velocity_coord = vel
        for t, value in ((1, False), (2, True), (end, True), (end+1, False)):
            flow.use_inflow = value
            flow.keyframe_insert(data_path='use_inflow', frame=t)
    sc.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'muzzle.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Muzzle gas solve failed')


if __name__ == '__main__':
    solve(Path(sys.argv[sys.argv.index('--')+1]).resolve())
