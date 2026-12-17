"""Blender 5.3 Mantaflow. A masonry opening seen from outside (+Y), sill at Z=0."""
from math import sin
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_gas import cube, fluid

SHAPE = (96, 64, 96)
STEP = .016
LAST = 128
FPS = 24


def bake(path):
    path.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_end = LAST
    domain = cube((0, -.512, .56), tuple(n*STEP for n in SHAPE))
    gas = fluid(domain, 'DOMAIN').domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = max(SHAPE)
    gas.time_scale = .79
    gas.timesteps_max = 6
    gas.vorticity = .65
    gas.alpha = -.002
    gas.beta = 1.16
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 34
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = .91
    gas.flame_vorticity = 1.07
    gas.flame_smoke = .56
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(path)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, LAST

    # The fire rolls over the sill and against the underside of a 1.12 m high opening.
    for x, z, w, h in [(-.65, .56, .30, 1.6), (.65, .56, .30, 1.6),
                        (0, -.12, 1., .24), (0, 1.24, 1., .24)]:
        part = cube((x, -.16, z), (w, .32, h))
        fluid(part, 'EFFECTOR').effector_settings.surface_distance = .008

    for i, (x, y, z, r) in enumerate([(-.29, -.51, -.025, .112), (.13, -.66, -.042, .136),
                                      (.32, -.42, .04, .075), (-.08, -.376, .10, .061)]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(x, y, z))
        flow = fluid(bpy.context.object, 'FLOW').flow_settings
        flow.flow_type = 'BOTH'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .48
        flow.volume_density = 1.
        flow.density = .2
        flow.temperature = 1.11
        flow.use_initial_velocity = True
        flow.velocity_normal = .22
        for f in range(1, LAST+4, 3):
            a = sin(.26*f+i*2.43)
            b = sin(.54*f-i*3.17)
            flow.velocity_coord = (.25*b, .62+.28*a, .95+.34*a-.19*b)
            flow.fuel_amount = .79+.38*a+.31*b
            for prop in ('velocity_coord', 'fuel_amount'):
                flow.keyframe_insert(data_path=prop, frame=f)
    sc.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(path/'hearth.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Hearth bake failed')


if __name__ == '__main__':
    bake(Path(sys.argv[sys.argv.index('--')+1]).resolve())
