"""Blender CPU gas sources for the six Battle sprite sequences."""
import math
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[3] / 'Saved/Court/Combat'
# fps at playback is independent of solver time. Keep some pre-roll for the loop.
# duration, noise seed, radial spread, rise, heat, injection frames, fuel
CUES = {
    'fireball': (.5, 74, 3.8, 3.5, 1.4, 5, 1.65),
    'dirt_column': (1.5, 94, 2.1, 7.8, .32, 7, 0),
    'smoke_heavy': (8, 14, 1.35, 2.8, .69, 29, 0),
    'smoke_light': (6, 32, .89, 2.7, .47, 18, 0),
    'dust_burst': (2, 125, 4.2, 1.5, .03, 9, 0),
    'fire_loop': (2, 49, .6, 2.5, 1.2, 120, 1.2),
}


def bake(name, resolution):
    import bpy
    duration, seed, speed, rise, heat, length, fuel = CUES[name]
    rng = Random(seed)
    loop = name == 'fire_loop'
    out = ROOT/f'Gas{resolution}'/name
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.render.fps = 30
    sc.frame_end = 112 if loop else 64
    # Full domain for a stable orthographic projection. All art in local units.
    bpy.ops.mesh.primitive_cube_add(size=10, location=(0, 0, 5))
    domain = bpy.context.object
    domain.name = name
    md = domain.modifiers.new('Gas', 'FLUID')
    md.fluid_type = 'DOMAIN'
    bpy.context.view_layer.update()
    gas = md.domain_settings
    gas.domain_type = 'GAS'
    gas.resolution_max = resolution
    gas.time_scale = {'fireball': .86, 'fire_loop': .93, 'dust_burst': .94}.get(name, 1.26)
    gas.timesteps_max = 5
    gas.vorticity = .61 if fuel else .47
    gas.alpha = -.004
    gas.beta = 1.
    gas.use_dissolve_smoke = True
    gas.dissolve_speed = 27 if loop else 53
    gas.use_dissolve_smoke_log = True
    gas.use_collision_border_bottom = True
    if fuel:
        gas.burning_rate = .84 if loop else .65
        gas.flame_vorticity = .58
        gas.flame_smoke = .57
    gas.cache_type = 'MODULAR'
    gas.cache_directory = str(out)
    gas.cache_data_format = 'OPENVDB'
    gas.cache_frame_start = 1
    gas.cache_frame_end = sc.frame_end
    domain.display_type = 'WIRE'
    for i in range(10):
        az = i*math.tau/9 + rng.uniform(-.28, .28)
        dx, dy = math.cos(az), math.sin(az)
        radial = rng.uniform(.29, .83) if i else 0
        radius = rng.uniform(.28, .58) if i else .67
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius,
            location=(dx*radial, dy*radial, radius + rng.uniform(-.15, .27)))
        ob = bpy.context.object
        mod = ob.modifiers.new('Inflow', 'FLUID')
        mod.fluid_type = 'FLOW'
        bpy.context.view_layer.update()
        f = mod.flow_settings
        f.flow_type = 'BOTH' if fuel else 'SMOKE'
        f.flow_behavior = 'INFLOW'
        f.surface_distance = .6
        f.volume_density = 1
        f.density = rng.uniform(.58, 1)
        f.temperature = heat*rng.uniform(.7, 1.32)
        f.fuel_amount = fuel*rng.uniform(.61, 1.23)
        f.use_initial_velocity = True
        v = speed*rng.uniform(.52, 1.4) if i else 0.
        f.velocity_normal = speed*.31
        f.velocity_coord = (v*dx, v*dy, rise*rng.uniform(.35, 1.2) if i else rise)
        if not loop:
            end = max(1, round(length*rng.uniform(.52, 1)))
            f.use_inflow = True
            f.keyframe_insert(data_path='use_inflow', frame=end)
            f.use_inflow = False
            f.keyframe_insert(data_path='use_inflow', frame=end+1)
        ob.hide_render = True
    sc.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    if bpy.ops.fluid.bake_data() != {'FINISHED'}:
        raise RuntimeError(name)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    print('Baked', name, resolution, sc.frame_end, duration, flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    for effect in args[1:]:
        bake(effect, int(args[0]))
