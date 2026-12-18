"""Blender 5.3 gas for a fire spreading along and between fallen rafters."""
from math import sin
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gable import FUELS
from house_gas import cube, fluid

SHAPE = (128, 96, 128)
STEP = .025
LAST = 128
FPS = 24


def bake(path):
    path.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_end = LAST
    domain = cube((0., 0., 1.30), tuple(n*STEP for n in SHAPE))
    gas = fluid(domain, 'DOMAIN').domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = max(SHAPE)
    gas.time_scale = .86
    gas.timesteps_max = 6
    gas.vorticity = .69
    gas.alpha = -.003
    gas.beta = 1.52
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 30
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    gas.burning_rate = .84
    gas.flame_vorticity = 1.15
    gas.flame_smoke = .63
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(path)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start, gas.cache_frame_end = 1, LAST
    # Obstructions split the rising tongues and leave a pocket of recirculating gas.
    for loc, size, rot in [((0., 0., -.22), (3.2, 2.4, .18), (0., 0., 0.)),
                           ((-.35, .03, .19), (1.83, .135, .15), (0., -.21, .32)),
                           ((.42, .31, .27), (.175, 1.48, .18), (.19, 0., -.33))]:
        part = cube(loc, size, rot)
        fluid(part, 'EFFECTOR').effector_settings.surface_distance = .012

    for i, (x, y, r) in enumerate(FUELS):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(x, y, -.02))
        flow = fluid(bpy.context.object, 'FLOW').flow_settings
        flow.flow_type = 'BOTH'
        flow.flow_behavior = 'INFLOW'
        flow.surface_distance = .43
        flow.volume_density = 1.
        flow.density = .24
        flow.temperature = 1.25
        flow.use_initial_velocity = True
        flow.velocity_normal = .21
        for f in range(1, LAST+4, 3):
            a = sin(.218*f-i*2.12)
            b = sin(.49*f+i*1.35)
            flow.velocity_coord = (.19*b, .13*a, 1.3+.53*a+.27*b)
            flow.fuel_amount = .91+.45*a-.31*b
            for prop in ('velocity_coord', 'fuel_amount'):
                flow.keyframe_insert(data_path=prop, frame=f)
    sc.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(path/'bay.blend'))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError('Roof fire solve failed')


if __name__ == '__main__':
    bake(Path(sys.argv[sys.argv.index('--')+1]).resolve())
