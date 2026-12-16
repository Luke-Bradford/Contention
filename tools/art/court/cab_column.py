"""Low-resolution outdoor continuation for smoke rising above the damaged roof."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cab_fire import FPS, TAIL_CENTRE, TAIL_COUNT, TAIL_SIZE, TAIL_STEP
from cab_gas import cube, fluid


def bake(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_end = TAIL_COUNT
    domain = cube(TAIL_CENTRE, TAIL_SIZE, (0., 0., 0.))
    gas = fluid(domain, 'DOMAIN').domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = round(max(TAIL_SIZE)/TAIL_STEP)
    gas.time_scale = 1.21
    gas.timesteps_max = 4
    gas.vorticity = .58
    gas.alpha = -.007
    gas.beta = 2.45
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 65
    gas.use_dissolve_smoke_log = True
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(folder)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, TAIL_COUNT
    for point, radius, speed, windows in [
        ((2.69, -1.32, 3.04), .38, (-1.19, .46, 3.45), [(2, 26), (34, 91), (96, 136)]),
        ((3.51, -.51, 3.18), .31, (-1.03, .11, 3.04), [(9, 78), (82, 136)]),
        ((2.38, -.73, 3.33), .29, (-1.58, .52, 3.89), [(22, 53), (58, 104), (119, 136)])]:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=point)
        flow = fluid(bpy.context.object, 'FLOW').flow_settings
        flow.flow_type = 'SMOKE'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .65
        flow.volume_density = 1.
        flow.density = .89
        flow.temperature = 1.9
        flow.use_initial_velocity = True
        flow.velocity_normal = .24
        flow.velocity_coord = speed
        flow.use_inflow = False
        flow.keyframe_insert(data_path='use_inflow', frame=1)
        for first, last in windows:
            for k, on in ((first, True), (last+1, False)):
                flow.use_inflow = on
                flow.keyframe_insert(data_path='use_inflow', frame=k)
    sc.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'column.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Unable to bake rising smoke')


if __name__ == '__main__':
    bake(Path(sys.argv[sys.argv.index('--')+1]).resolve())
