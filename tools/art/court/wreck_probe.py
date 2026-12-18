"""Private SM6 check of installed split wrecks at RTS pixel scale. No images or levels saved."""
from math import atan, degrees, isfinite, radians, tan
from statistics import mean

import unreal as ue

from eject_gpu import R, asset, blank_stage
from wreck_import import FOLDER13, PANELS
from wreck_records import DOORS, PAIRS, SHAPES

WIDTH, HEIGHT = 320, 256


def run():
    world, actors = blank_stage()
    created = []
    target = R.create_render_target2d(world, WIDTH, HEIGHT)

    def spawn(kind):
        actor = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(actor)
        return actor

    def part():
        obj = spawn(ue.StaticMeshActor)
        obj.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return obj

    try:
        camera = spawn(ue.SceneCapture2D)
        capture = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                             fov_angle=degrees(2*atan(tan(radians(25))*WIDTH/1920)),
                             capture_source=ue.SceneCaptureSource.SCS_BASE_COLOR).items():
            capture.set_editor_property(key, val)
        body, head = part(), part()
        doors = {key: part() for key in DOORS}

        def measure():
            capture.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            y = [.2126*p.r+.7152*p.g+.0722*p.b for p in pixels]
            if len(y) != WIDTH*HEIGHT or not isfinite(sum(y)):
                raise ValueError('Invalid colour readback')
            return y

        def change(a, b):
            return sum(abs(p-q) for p, q in zip(a, b))

        for faction in ('adc', 'edp'):
            for lower, upper in PAIRS.values():
                name = '/SM_'+faction+'_ltv_'+lower
                whole = asset(FOLDER13+name)
                carrier = asset(PANELS+name+'_carrier')
                prefix = PANELS+name+'_'
                thrown = lower == 'turret_off'
                head.set_actor_hidden_in_game(thrown)
                if not thrown:
                    head.static_mesh_component.set_static_mesh(asset(FOLDER13+'/SM_'+faction+'_ltv_'+upper))
                    pin = carrier.find_socket('Turret').get_editor_property('relative_location')
                    head.set_actor_location_and_rotation(pin, ue.Rotator(yaw=29.), False, True)
                for key, obj in doors.items():
                    pin = carrier.find_socket('Door_'+key).get_editor_property('relative_location')
                    obj.set_actor_location(pin, False, True)
                shapes = {key: [asset(prefix+key+'_'+s) for s in SHAPES] for key in DOORS}
                ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
                for h, pitch in ((40, 42.17779), (150, 52.78174)):
                    d = 100*(h-1.)/tan(radians(pitch))
                    for sign, key in ((-1, 'neg_rear'), (1, 'pos_front')):
                        eye = ue.Vector(sign*d, 0., h*100)
                        view = ue.Rotator(pitch=-pitch, yaw=0 if sign < 0 else 180)
                        camera.set_actor_location_and_rotation(eye, view, False, True)
                        body.static_mesh_component.set_static_mesh(whole)
                        for obj in doors.values():
                            obj.set_actor_hidden_in_game(True)
                        capture.capture_scene()
                        original = measure()
                        body.static_mesh_component.set_static_mesh(carrier)
                        for label, obj in doors.items():
                            obj.static_mesh_component.set_static_mesh(shapes[label][0])
                            obj.set_actor_hidden_in_game(False)
                        fitted = measure()
                        visible = [p for p in fitted if p > .001]
                        if not visible or not .006 < mean(visible) < .065:
                            raise ValueError('Check body paint '+name)
                        split = change(original, fitted)/sum(fitted)
                        obj = doors[key]
                        damaged = []
                        for variant in shapes[key][1:]:
                            obj.static_mesh_component.set_static_mesh(variant)
                            damaged.append(measure())
                        obj.set_actor_hidden_in_game(True)
                        gone = measure()
                        camera.set_actor_location(ue.Vector(sign*d, 10000., h*100), False, True)
                        away = measure()
                        camera.set_actor_location(eye, False, True)
                        returned = measure()
                        obj.set_actor_hidden_in_game(False)
                        obj.static_mesh_component.set_static_mesh(shapes[key][0])
                        reset = measure()
                        signals = [change(a, b) for a, b in zip([fitted, *damaged], [*damaged, gone])]
                        drift = max(change(fitted, reset), change(gone, returned))
                        overlap = sum(a > .001 and b > .001 for a, b in zip(original, fitted))
                        union = sum(max(a, b) > .001 for a, b in zip(original, fitted))
                        if min(signals) < .01 or drift > .001 or sum(map(abs, away)) > .001:
                            raise ValueError(f'Check door state {name} {key} {h} m, changes {signals}, drift {drift}')
                        if not union or overlap/union < .90:
                            raise ValueError(f'Check body alignment {name} {key} {h} m')
                        ue.log(f'CHAR {name} {h} {key} mean {mean(visible):.5f} split {split:.5f} '
                               f'overlap {overlap/union:.5f} glass bend lose {signals} drift {drift:.5f}')
    finally:
        try:
            if [obj for obj in reversed(created) if not actors.destroy_actor(obj)]:
                raise RuntimeError('Could not clean up private level')
        finally:
            R.release_render_target2d(target)
