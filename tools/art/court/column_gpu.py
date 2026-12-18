"""UE 5.8 D3D12, blank private level. Read linear pixels in memory, no capture files."""
import json
from pathlib import Path
from math import cos, isfinite, radians, sin

import unreal as ue

LIB = ue.EditorAssetLibrary
RENDER = ue.RenderingLibrary
WIDTH, HEIGHT = 240, 135


def run(vale=False, material='M_RoofSmoke'):
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Use an empty temporary stage')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    created = []
    cube = LIB.load_asset('/Engine/BasicShapes/Cube')
    mat = LIB.load_asset('/Game/Bench/Court/RoofSmoke/'+material)
    if not mat:
        raise ValueError(material)
    roof_mesh = LIB.load_asset('/Game/Environment/Buildings/Meshes/SM_village_house_1')
    # The small verification project only needs one house. The full survey needs
    # every installed Vale mesh and the game's SM6 shader target.
    models = {}
    if vale:
        roots = json.loads(Path(__file__).with_name('column_roots.json').read_bytes())
        for name, row in roots.items():
            if row['source'] == 'UE':
                mesh = LIB.load_asset('/Game/Environment/Buildings/Meshes/SM_'+name)
                if not mesh:
                    raise ValueError('Missing Vale model '+name)
                models[name] = mesh, row
        if not models:
            raise ValueError('No Vale models')
    target = RENDER.create_render_target2d(world, WIDTH, HEIGHT)

    def spawn(kind, loc):
        a = actors.spawn_actor_from_class(kind, ue.Vector(*loc), ue.Rotator(), transient=True)
        created.append(a)
        return a

    def retire(a):
        # Untrack before the engine call. An exception must not schedule a second destroy.
        created.remove(a)
        if not actors.destroy_actor(a):
            raise RuntimeError('Could not retire the test actor')

    def box(loc):
        a = spawn(ue.StaticMeshActor, loc)
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_static_mesh(cube)
        c.set_cast_shadow(False)
        return a

    try:
        plume = box((0, 0, 1600))
        dyn = plume.static_mesh_component.create_dynamic_material_instance(0, mat)
        cam = spawn(ue.SceneCapture2D, (0, 0, 0))
        c = cam.capture_component2d
        for k, v in dict(capture_every_frame=False, capture_on_movement=False, fov_angle=50.,
                         capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR,
                         texture_target=target).items():
            c.set_editor_property(k, v)

        def frame(cycle=.0, density=1., lean=0., sun=.65, heat=1., sky=1., start=0., end=32.):
            # Wind across the view, component local X aligned with world +Y.
            plume.set_actor_location_and_rotation(ue.Vector(0, 1600*lean, 1600),
                                                  ue.Rotator(yaw=90.), False, True)
            plume.set_actor_scale3d(ue.Vector(18+32*lean, 18, 32))
            for k, v in dict(Cycle=cycle, Load01=density, CosYaw=0., SinYaw=1., Lean=lean, SunX=sun,
                             SunY=.0, Skylight=sky, Ember=heat, StartM=start, EndM=end).items():
                dyn.set_scalar_parameter_value(k, v)
            c.capture_scene()
            raw = RENDER.read_render_target_raw(world, target, False)
            if not raw or len(raw) != WIDTH*HEIGHT:
                raise ValueError('No GPU data')
            red = [p.r for p in raw]
            if not all(map(isfinite, red)):
                raise ValueError('Non-finite output')
            return red

        def centre(red):
            return sum((i % WIDTH)*v for i, v in enumerate(red))/sum(red)

        def difference(a, b):
            return sum(abs(u-v) for u, v in zip(a, b))/sum(a)

        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
        owner = spawn(ue.StaticMeshActor, (0, 0, 0))
        owner.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        batch = lib.get_associated_object(lib.get_data(handle))
        if not batch:
            raise RuntimeError(str(why))
        batch.set_mobility(ue.ComponentMobility.MOVABLE)
        batch.set_static_mesh(cube)
        batch.set_material(0, mat)
        batch.set_num_custom_data_floats(11)
        batch.set_cast_shadow(False)
        for y in (-1300, 1300):
            batch.add_instance(ue.Transform(location=ue.Vector(0, y, 1600), scale=ue.Vector(18, 18, 32)),
                               world_space=True)
        plume.set_actor_hidden_in_game(True)

        def pair(a, b, phase=.38):
            for j, load in enumerate((a, b)):
                data = (j*phase, load, 1., 0., 0., .65, 0., 1., 1., 0., 32.)
                for i, v in enumerate(data):
                    if not batch.set_custom_data_value(j, i, v, i == 10):
                        raise ValueError('ISM data')
            c.capture_scene()
            raw = RENDER.read_render_target_raw(world, target, False)
            values = [p.r for p in raw]
            if len(values) != WIDTH*HEIGHT or not all(map(isfinite, values)):
                raise ValueError('Invalid ISM capture')
            return [sum(v for i, v in enumerate(values) if (i % WIDTH)//(WIDTH//2) == k) for k in (0, 1)]

        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def check_batch():
            for h, angle in ((40, 42.17779), (150, 52.78174)):
                pitch = radians(angle)
                distance = 100*(h-8)*cos(pitch)/sin(pitch)
                cam.set_actor_location_and_rotation(ue.Vector(-distance, 0, 100*(h-8)),
                                                    ue.Rotator(pitch=-angle), False, True)
                empty, west, east, both = pair(0., 0.), pair(1., 0.), pair(0., 1.), pair(1., 1.)
                changed = pair(1., 1., phase=.78)
                ue.log(f'COLUMN1035 batch h={h} empty={empty} left={west} right={east} both={both} shift={changed}')
                if (sum(empty) > .01 or west[0] < 1. or east[1] < 1. or west[1]+east[0] > .01
                        or abs(west[0]-both[0])+abs(east[1]-both[1]) > .01
                        or abs(changed[0]-both[0]) > .01 or abs(changed[1]-both[1]) < .01):
                    raise ValueError('Instance cross-talk')

        def through(reference):
            base = frame(density=0.)
            return sum(abs(r-b) for r, b in zip(frame(), base))/sum(reference)

        check_batch()
        pair(0., 0.)
        plume.set_actor_hidden_in_game(False)
        for h, angle in ((40, 42.17779), (150, 52.78174)):
            # Roof centre at +8 m above ground, aim at it. Also test from within the volume.
            pitch = radians(angle)
            distance = 100*(h-8)*cos(pitch)/sin(pitch)
            cam.set_actor_location_and_rotation(ue.Vector(-distance, 0, 100*(h-8)),
                                                ue.Rotator(pitch=-angle), False, True)
            frame()
            ref = frame()
            if sum(ref) < 1.:
                raise ValueError('Blank smoke')
            off = sum(frame(density=0.))/sum(ref)
            day = difference(ref, frame(sun=-.65))
            heat = sum(frame(sky=0.))/sum(ref)
            dark = sum(frame(sky=0., heat=0.))/sum(ref)
            change = difference(ref, frame(cycle=.25))
            seam = difference(ref, frame(cycle=1.))
            wind = centre(frame(lean=.55))-centre(ref)
            short = sum(frame(end=4.))/sum(ref)
            cold = sum(frame(start=29.))/sum(ref)
            # Measure the smoke contribution behind a wall and then inside a split volume.
            wall = box((-1300, 0, 1600))
            wall.set_actor_scale3d(ue.Vector(.2, 120, 120))

            full = through(ref)
            wall.set_actor_location(ue.Vector(0, 0, 1600), False, True)
            partial = through(ref)
            retire(wall)
            ue.log(f'COLUMN1035 h={h} red={sum(ref):.3f} off={off:.4f} sun={day:.4f} '
                   f'heat={heat:.4f} dark={dark:.4f} motion={change:.4f} wrap={seam:.4f} '
                   f'windPx={wind:.2f} start={short:.4f} tail={cold:.4f} wall={full:.4f} split={partial:.4f}')
            if (off > .001 or day < .02 or heat <= 0 or dark > .001 or change < .02 or seam > .001
                    or wind < 1 or short >= .8 or cold > .2 or full > .001 or not .02 < partial < .99):
                raise ValueError(f'Unexpected smoke response at {h}')
            # The installed west_2 alias uses village_house_1. This fixture places the run-20
            # mesh at its original map 01 centroid relative to the fire cell centre (489,467).
            # Its pivot is sunk 10 cm. Here the trial column starts at +6 m above the base.
            cam.set_actor_location_and_rotation(ue.Vector(-100*(h-6)*cos(pitch)/sin(pitch), 0, 100*(h-6)),
                                                ue.Rotator(pitch=-angle), False, True)
            clear_foot = sum(frame(end=3.5))
            clear_full = sum(frame())
            house = box((-33.33435, 133.33435, -610))
            if not house.static_mesh_component.set_static_mesh(roof_mesh):
                raise ValueError('House mesh')
            base = frame(density=0.)
            foot = sum(abs(r-b) for r, b in zip(frame(end=3.5), base))/clear_foot
            body = sum(abs(r-b) for r, b in zip(frame(), base))/clear_full
            retire(house)
            ue.log(f'COLUMN1035 house h={h} first3.5m={foot:.4f} whole={body:.4f}')
            if not 0. < foot < .95 or not foot < body < 1.01:
                raise ValueError('Unexpected roof contact')
        for name, (mesh, row) in models.items():
            x, y = row['local_en_m']
            z = row['root_m']
            house = box((-100*x, 100*y, -100*z-10))
            if not house.static_mesh_component.set_static_mesh(mesh):
                raise ValueError('Could not set '+name)
            for h, angle in ((40, 42.17779), (150, 52.78174)):
                pitch = radians(angle)
                d = 100*(h-z)*cos(pitch)/sin(pitch)
                for yaw in range(0, 360, 90):
                    view = ue.Vector(-d*cos(radians(yaw)), -d*sin(radians(yaw)), 100*(h-z))
                    cam.set_actor_location_and_rotation(view, ue.Rotator(pitch=-angle, yaw=yaw), False, True)
                    house.set_actor_hidden_in_game(True)
                    clear_foot, clear_full = sum(frame(end=3.5)), sum(frame())
                    house.set_actor_hidden_in_game(False)
                    base = frame(density=0.)
                    foot = sum(abs(r-b) for r, b in zip(frame(end=3.5), base))/clear_foot
                    body = sum(abs(r-b) for r, b in zip(frame(), base))/clear_full
                    ue.log(f'COLUMN1035 Vale {name} h={h} yaw={yaw} foot={foot:.4f} body={body:.4f}')
                    if not 0. <= foot < .95 or not max(.5, foot) < body < 1.01:
                        raise ValueError(f'Check the roof on {name} h={h} yaw={yaw}')
            retire(house)
        eye = ue.Vector(0, 0, 1250)
        cam.set_actor_location_and_rotation(eye, ue.Rotator(pitch=-10.), False, True)
        if sum(frame()) < 1.:
            raise ValueError('Column vanished from inside')
        # Exercise the same pool after heavy material changes, spawning and removal in this world.
        plume.set_actor_hidden_in_game(True)
        check_batch()
        ue.log('COLUMN1035 checked camera response')
    finally:
        try:
            # These actors are transient. Never repeat a failed destroy. Report
            # each failure and still attempt all other actors before releasing the target.
            failures = []
            for a in reversed(created):
                try:
                    if not actors.destroy_actor(a):
                        failures.append('destroy_actor returned false')
                except Exception as exc:
                    failures.append(str(exc))
            if failures:
                raise RuntimeError(f'Actor cleanup failed: {failures}')
        finally:
            RENDER.release_render_target2d(target)


if __name__ == '__main__':
    run()
