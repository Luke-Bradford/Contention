"""Numerical screen checks only. Run in a second, empty UE 5.8 stage process."""
import json
from math import atan, degrees, isfinite, radians, tan

import unreal as ue

from eject_gpu import R, asset, blank_stage
from plate_import import NAMES, ROOT

SITES = ((.18, .23), (.45, .55), (.68, .42), (.81, .66), (.57, .32), (.35, .38))
V = ue.Vector
ROT = ue.Rotator


def run(path):
    world, actors = blank_stage()
    table = json.loads(path.read_bytes())
    draws = []
    for faction in ('adc', 'edp'):
        for state in ('', 'burnt_', 'disabled_', 'turret_off_'):
            folder = 'Wreck13/Doors' if state else 'DoorTest/Run13'
            material = asset(ROOT+'/M_Plate13_'+('char' if state else faction))
            for key in ('neg_front', 'neg_rear', 'pos_front', 'pos_rear'):
                for shape in ('whole', 'broken', 'bent'):
                    tag = f'SM_{faction}_ltv_{state}{key}_{shape}'
                    mesh = asset('/Game/Bench/Court/Combat/'+folder+'/'+tag)
                    quad = table.pop(tag)
                    if len(quad) != 4 or any(len(p) != 3 or not all(map(isfinite, p)) for p in quad):
                        raise ValueError(tag)
                    span = 160. if key.endswith('front') else 138.
                    values = [x for p in quad for x in (*p, 0.)]+[0.]*16
                    values[3] = span
                    draws.append((mesh, material, values, 1 if key.startswith('neg') else -1, bool(state)))
    if table:
        raise ValueError('Unexpected sheets')
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

    width, height = 142, 118
    target = R.create_render_target2d(world, width, height)
    created = []

    def spawn(kind):
        actor = actors.spawn_actor_from_class(kind, V(), ROT(), transient=True)
        created.append(actor)
        return actor

    def capture():
        lens.capture_scene()
        pixels = R.read_render_target_raw(world, target, False)
        values = [p.r+p.g+p.b for p in pixels]
        if len(values) != width*height or not isfinite(sum(values)):
            raise RuntimeError('Invalid readback')
        return values

    try:
        camera = spawn(ue.SceneCapture2D)
        lens = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)),
                             capture_source=ue.SceneCaptureSource.SCS_BASE_COLOR).items():
            lens.set_editor_property(key, val)
        door = spawn(ue.StaticMeshActor)
        comp = door.static_mesh_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        for mesh, finish, data, sign, wreck in draws:
            door.set_actor_location_and_rotation(V(80., 0., 103.), ROT(yaw=-90. if wreck else 0.), False, True)
            comp.set_static_mesh(mesh)
            original = mesh.get_material(0)
            for h, pitch in ((40, 42.17779), (150, 52.78174)):
                d = 100*(h-1.)/tan(radians(pitch))
                camera.set_actor_location_and_rotation(V(0., sign*d, 100*h), ROT(pitch=-pitch, yaw=-sign*90.),
                                                       False, True)
                comp.set_material(0, original)
                base = capture()

                def changed():
                    return sum(abs(x-y) > .01 for x, y in zip(capture(), base))

                comp.set_material(0, finish)
                if any(comp.get_custom_primitive_data_index_for_vector_parameter(k) != i*4
                       for i, k in enumerate(NAMES)):
                    raise ValueError('Wrong primitive data layout')
                comp.set_custom_primitive_data_float_array(0, data)
                if changed():
                    raise ValueError('Empty finish changed '+mesh.get_name())
                counts = []
                for u, v in SITES:
                    for radius in (9., -6.):
                        comp.set_custom_primitive_data_vector4(28, ue.Vector4(u, v, .28, radius))
                        counts.append(changed())
                comp.set_custom_primitive_data_float_array(0, [0.]*32)
                if changed() or not max(counts[::2]) or not max(counts[1::2]):
                    raise ValueError(f'Check {mesh.get_name()} at {h} m {counts}')
                ue.log(f'PLATE {mesh.get_name()} {h} {counts}')
                comp.set_material(0, original)
    finally:
        for actor in reversed(created):
            actors.destroy_actor(actor)
        R.release_render_target2d(target)
    ue.log(f'PLATE checked {len(draws)} panels at two scales')
