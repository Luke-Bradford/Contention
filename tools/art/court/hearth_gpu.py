"""Read UE linear buffers in an isolated empty project. Use a crop at native tactical pixel pitch."""
from hashlib import sha256
import json
from math import atan, cos, degrees, isfinite, radians, sin, tan

import unreal as ue

from hearth import bounds, check_pair, panel, templates
from hearth_import import BASE, FAMILIES, ROOT, asset

R = ue.RenderingLibrary
W, H = 240, 160
FOCUS_CM = 200.


def set_data(batch, i, data):
    for j, value in enumerate(data):
        if not batch.set_custom_data_value(i, j, value, j == len(data)-1):
            raise ValueError('Could not update the fire batch')


def run(folder, contacts):
    doc = json.loads((folder/'hearth.json').read_bytes())
    raw = (contacts/'ruin_fire.json').read_bytes()
    if sha256(raw).hexdigest() != doc['ruin_fire_sha256']:
        raise ValueError('Changed contacts')
    pieces = json.loads(raw)['pieces']
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Run on a private blank level')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    created = []
    target = R.create_render_target2d(world, W, H)

    def spawn(kind):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        return a

    def component(mesh, n):
        owner = spawn(ue.StaticMeshActor)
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
        batch.set_static_mesh(mesh)
        batch.set_num_custom_data_floats(n)
        batch.set_cast_shadow(False)
        return owner, batch

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*W/1920)), texture_target=target).items():
            c.set_editor_property(key, val)

        def take(base=False):
            mode = ue.SceneCaptureSource
            c.set_editor_property('capture_source', mode.SCS_BASE_COLOR if base else mode.SCS_SCENE_COLOR_HDR)
            c.capture_scene()
            col = [p.r for p in R.read_render_target_raw(world, target, False)]
            if len(col) != W*H or not all(map(isfinite, col)):
                raise ValueError('Missing or invalid GPU readback')
            return col

        def view(h, angle, focus=FOCUS_CM):
            pitch = 42.17779 if h == 40 else 52.78174
            d = 100*(h-2.)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(
                ue.Vector(focus-d*sin(radians(angle)), d*cos(radians(angle)), 100*h),
                ue.Rotator(pitch=-pitch, yaw=angle-90.), False, True)

        cube = asset('/Engine/BasicShapes/Cube')
        barrier = spawn(ue.StaticMeshActor)
        barrier.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        barrier.static_mesh_component.set_static_mesh(cube)
        barrier.set_actor_scale3d(ue.Vector(16., .3, 15.))
        barrier.set_actor_location(ue.Vector(200., 80., 200.), False, True)
        barrier.set_actor_hidden_in_game(True)
        # Window panel sits 12 mm proud of the procedural wall. Use an opaque backing first.
        solid = spawn(ue.StaticMeshActor)
        solid.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        solid.static_mesh_component.set_static_mesh(cube)
        solid.set_actor_location(ue.Vector(200., -8.8, 200.), False, True)
        solid.set_actor_scale3d(ue.Vector(8., .2, 5.))
        solid.set_actor_hidden_in_game(True)
        pane_owner, panes = component(cube, 10)
        panes.set_material(0, asset(ROOT+'/M_HearthPane'))
        centre, size, ratios = panel(1.2, 1.4, .5, 1.6)
        loc = ue.Vector(200., 100*centre[1], 90.+100*centre[2])
        panes.add_instance(ue.Transform(location=loc, scale=ue.Vector(*size)), world_space=True)
        template = next(templates(doc, pieces))

        def panel_data(phase, level, stain=0., heat=0.):
            set_data(panes, 0, [phase, level, 0., stain, heat, *ratios, *template])

        pane_owner.set_actor_hidden_in_game(True)
        panel_data(0., 0.)
        _, fires = component(cube, 3)
        fires.set_material(0, asset(ROOT+'/M_Hearth'))
        walls = []
        for family in FAMILIES:
            key = f'r14_{family}_wall_4m_2f_crest_a'
            openings = pieces[key]['openings']
            check_pair(openings, FOCUS_CM)
            mesh = asset(f'{BASE}/Pieces/{key}/{key}/StaticMeshes/SM_{key}')
            owner, wall = component(mesh, 10)
            owner.set_actor_hidden_in_game(True)
            mat = wall.create_dynamic_material_instance(0, asset(ROOT+'/M_Streak_'+family))
            mat.set_scalar_parameter_value('FirstTile', doc['first'][key])
            mat.set_scalar_parameter_value('WindowCount', len(openings))
            wall.add_instance(ue.Transform(), world_space=True)
            set_data(wall, 0, [0.]*10)
            wall.add_instance(ue.Transform(location=ue.Vector(400., 0., 0.)), world_space=True)
            set_data(wall, 1, [0.]*10)
            walls.append((family, owner, wall))
            for slot in openings:
                centre, size = bounds(slot)
                loc = ue.Vector(*(100*x for x in centre))
                i = fires.add_instance(ue.Transform(location=loc, scale=ue.Vector(*size)), world_space=True)
                set_data(fires, i, [0., 0., 0.])
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def halves(a, b):
            return [sum(abs(v-u) for j, (v, u) in enumerate(zip(a, b)) if (j % W)//(W//2) == k) for k in (0, 1)]

        def delta(a, b):
            return sum(abs(v-u) for v, u in zip(a, b))

        for k, (family, owner, wall) in enumerate(walls):
            owner.set_actor_hidden_in_game(False)
            for h in (40, 150):
                view(h, 0)
                take(True)
                clean = take(True)
                marks = []
                for left, right in ((.45, 0.), (1., 0.), (0., 1.), (0., 0.)):
                    set_data(wall, 0, [left, right]+[0.]*8)
                    after = take(True)
                    if left+right > 0 and sum(after) >= sum(clean):
                        raise ValueError(f'No darkening on {family}')
                    marks.append(halves(clean, after))
                blank = take()
                set_data(wall, 0, [0.]*5+[1.]+[0.]*4)
                heat = halves(blank, take())
                set_data(wall, 0, [0.]*10)
                set_data(fires, k*2, [.2, 1., 0.])
                flame = take()
                left = halves(blank, flame)
                set_data(fires, k*2, [.45, 1., 0.])
                motion = delta(flame, take())
                set_data(fires, k*2, [.2, 0., 0.])
                set_data(fires, k*2+1, [.5, 1., 1.])
                right = halves(blank, take())
                set_data(fires, k*2+1, [0., 0., 0.])
                reset = delta(blank, take())
                if family == 'render':
                    powers = []
                    for j in range(64):
                        set_data(fires, k*2, [j/64, 1., 0.])
                        powers.append(delta(blank, take()))
                    set_data(fires, k*2, [0., 0., 0.])
                    ue.log(f'HEARTH cycle h={h} min={min(powers):.3f} max={max(powers):.3f}')
                    if min(powers) <= 0 or min(powers) == max(powers):
                        raise ValueError('Blank or frozen window')
                ue.log(f'HEARTH {family} h={h} marks={marks} heat={heat} '
                       f'left={left} right={right} motion={motion:.4f} reset={reset:.4f}')
                early, late, other, clear = marks
                if not (0 < early[0] < late[0] and other[1] > 0 and sum(clear) < .001
                        and late[1] < .12*late[0] and other[0] < .12*other[1]
                        and heat[0] > 0 and heat[1] < .12*heat[0] and left[0] > .01 and right[1] > .01
                        and left[1] < .001 and right[0] < .001 and motion > .01 and reset < .001):
                    raise ValueError('Check slot independence, motion and reset')
                for angle in (-35, 0, 35):
                    view(h, angle)
                    ref = take()
                    set_data(fires, k*2, [.2, 1., 0.])
                    masked = delta(ref, take())
                    owner.set_actor_hidden_in_game(True)
                    free = sum(take())
                    owner.set_actor_hidden_in_game(False)
                    barrier.set_actor_hidden_in_game(False)
                    covered = take()
                    set_data(fires, k*2, [0., 0., 0.])
                    blocked = delta(covered, take())
                    barrier.set_actor_hidden_in_game(True)
                    ue.log(f'HEARTH sight {family} h={h} angle={angle} '
                           f'visible={masked/free:.4f} occluded={blocked:.5f}')
                    if not 0 < masked < free or blocked > .001:
                        raise ValueError('Check wall occlusion')
                view(h, 0, focus=400)
                cold = take(True)
                for i in range(2):
                    set_data(wall, i, [1.]+[0.]*9)
                    sides = halves(cold, take(True))
                    set_data(wall, i, [0.]*10)
                    if sides[i] <= .1 or sides[1-i] > .001:
                        raise ValueError(f'Repeated wall cross-talk {sides}')
            owner.set_actor_hidden_in_game(True)
        pane_owner.set_actor_hidden_in_game(False)
        solid.set_actor_hidden_in_game(False)
        for h in (40, 150):
            for yaw in (-35, 0, 35, 180):
                view(h, yaw)
                panel_data(0., 0.)
                off = take()
                panel_data(.2, 1.)
                first = take()
                signal = delta(off, first)
                panel_data(.5, 1.)
                motion = delta(first, take())
                panel_data(0., 0., 1., 1.)
                glow = delta(off, take())
                barrier.set_actor_hidden_in_game(False)
                panel_data(.2, 1., 1., 1.)
                covered = take()
                panel_data(0., 0.)
                blocked = delta(covered, take())
                barrier.set_actor_hidden_in_game(True)
                ue.log(f'HEARTH pane h={h} angle={yaw} fire={signal:.4f} '
                       f'motion={motion:.4f} surround={glow:.4f} blocked={blocked:.6f}')
                if (blocked > .001 or (yaw == 180 and max(signal, motion, glow) > .001)
                        or (yaw != 180 and min(signal, motion, glow) <= .01)):
                    raise ValueError('Solid panel projection')
        ue.log('HEARTH checked room contacts')
    finally:
        try:
            failures = []
            for a in reversed(created):
                try:
                    if not actors.destroy_actor(a):
                        failures.append('actor cleanup')
                except Exception as exc:
                    failures.append(str(exc))
            if failures:
                raise RuntimeError(failures)
        finally:
            R.release_render_target2d(target)
