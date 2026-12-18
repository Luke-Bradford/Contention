"""UE 5.8 GPU readback for #1081. Run in a private blank project with copies of the run-13 tanks."""
from math import atan, cos, degrees, isfinite, radians, sin, tan
import statistics
from time import perf_counter_ns

import unreal as ue

from muzzle import SAMPLES, pose
from muzzle_import import ROOT, PARAMS, asset

R = ue.RenderingLibrary


def transform(x, y, z, scale, yaw=0.):
    t = ue.Transform(location=ue.Vector(100*x, 100*y, 100*z), scale=ue.Vector(*scale))
    t.set_editor_property('rotation', ue.Quat(0., 0., sin(yaw*.5), cos(yaw*.5)))
    return t


def set_data(batch, i, data):
    for j, value in enumerate(data):
        if not batch.set_custom_data_value(i, j, value, j == len(data)-1):
            raise ValueError('Could not update the shot batch')


def check_tips():
    """Compare the measured source contacts to the lip planes of the imported UE meshes."""
    from muzzle import barrel

    for side in ('adc', 'edp'):
        for damaged in (False, True):
            suffix = '_Damaged' if damaged else ''
            gun = asset(f'/Game/Units/Vehicles/SM_{side}_mbt_Turret{suffix}')
            pivot, tip = barrel(side+'_mbt', damaged, 0.)
            axis = [(b-a)/4.39 for a, b in zip(pivot, tip)]
            for lod in range(3):
                points = ue.ProceduralMeshLibrary.get_section_from_static_mesh(gun, lod, 0)[0]
                rim = []
                for v in points:
                    d = (v.x*.01-tip[0], v.y*.01-tip[1], v.z*.01-tip[2])
                    if sum(a*b for a, b in zip(d, axis)) > -.003:
                        rim.append(d)
                if len(rim) < 20 or any(abs(max(r)+min(r)) > .008 for r in zip(*rim)):
                    raise ValueError(f'Unexpected tip {side} {lod} {suffix} {len(rim)}')
    ue.log('BORE checked twelve barrel lips')


def run(timing=False, profile_folder=None, *, front=False, compare=False):
    if compare and (timing or front or profile_folder is not None):
        raise ValueError('Run the paired check separately')
    root = '/Game/Bench/Court/Front' if front else ROOT
    ue.log(f'BORE testing {root}')
    width, height = (1920, 1080) if timing else (512, 320)
    if compare:
        width, height = 1024, 640
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Run on a private blank level')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    created = []
    target = R.create_render_target2d(world, width, height)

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
            parent_handle=parent, new_class=(ue.InstancedStaticMeshComponent if mesh else ue.ProceduralMeshComponent)))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        batch = lib.get_associated_object(lib.get_data(handle))
        if not batch:
            raise RuntimeError(str(why))
        batch.set_mobility(ue.ComponentMobility.MOVABLE)
        if mesh:
            batch.set_static_mesh(mesh)
            batch.set_num_custom_data_floats(n)
        batch.set_cast_shadow(False)
        return owner, batch

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target).items():
            c.set_editor_property(key, val)

        c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        cube = asset('/Engine/BasicShapes/Cube')
        batches = {}
        for name in PARAMS:
            owner, b = component(cube, len(PARAMS[name]))
            b.set_material(0, asset(root+'/M_'+name))
            batches[name] = (owner, b)

        def slab():
            a = spawn(ue.StaticMeshActor)
            a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(cube)
            a.set_actor_scale3d(ue.Vector(110., 105., .5))
            return a

        ground, blocker = slab(), slab()
        ground.set_actor_location(ue.Vector(0., 0., -25.), False, True)
        blocker.set_actor_location(ue.Vector(0., 0., 760.), False, True)
        blocker.set_actor_hidden_in_game(True)
        tanks = {}
        for side in ('adc', 'edp'):
            for part in ('Hull', 'Turret'):
                mesh = asset(f'/Game/Units/Vehicles/SM_{side}_mbt_{part}')
                tanks[side, part] = component(mesh, 0)[1]
        grade = tuple(.08*y for _, y in SAMPLES)
        flat = (0.,)*9

        def init_shot(x, y, yaw, side, heights):
            def placed(rx, ry, rz, size):
                return transform(x+rx*cos(yaw)-ry*sin(yaw), y+rx*sin(yaw)+ry*cos(yaw), rz, size, yaw)

            # Both tanks have an identical trunnion and barrel in these private fixtures.
            tanks[side, 'Hull'].add_instance(placed(-6.2, 0., 0., (1., 1., 1.)), world_space=True)
            tanks[side, 'Turret'].add_instance(placed(-5.85, 0., 1.87, (1., 1., 1.)), world_space=True)
            for name, (_, batch) in batches.items():
                pos, size, data = pose(name, 0., 'earth', 0, heights if name == 'Lift' else ())
                offset = 0. if name == 'Lift' else 2.27
                i = batch.add_instance(placed(pos[0], pos[1], pos[2]+offset, size), world_space=True)
                set_data(batch, i, data)

        def view(h, angle):
            pitch = 42.17779 if h == 40 else 52.78174
            d = 100*(h-1.)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(
                ue.Vector(-d*sin(radians(angle)), d*cos(radians(angle)), 100*h),
                ue.Rotator(pitch=-pitch, yaw=angle-90.), False, True)

        if timing:
            for k in range(10):
                init_shot((k%5-2)*9.7, (k//5-.5)*13., -.43+.09*k, ('adc', 'edp')[k%2], flat)
            sun = spawn(ue.DirectionalLight)
            sun.set_actor_rotation(ue.Rotator(pitch=-35., yaw=215.), False)
            lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
            lamp.set_editor_property('intensity', 8.)
            lamp.set_cast_shadows(False)
        else:
            init_shot(0., 0., 0., 'adc', flat)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def write(k, t, dirt, grade_m, seed, lift=True, jet=True):
            for name, (_, b) in batches.items():
                on = lift if name == 'Lift' else jet
                _, _, values = pose(name, t if on else 0., dirt, seed, grade_m if name == 'Lift' else ())
                set_data(b, k, values)

        if timing:
            def measure(t, level):
                start = perf_counter_ns()
                for k in range(10):
                    write(k, t, 'dry_grass', flat, k*55)
                batches['Lift'][0].set_actor_hidden_in_game(level == 0)
                batches['Jet'][0].set_actor_hidden_in_game(level < 2)
                c.capture_scene()
                red = R.read_render_target_raw_pixel(world, target, width//2, height//2, False).r
                return (perf_counter_ns()-start)*1e-6, red

            for h in (40, 150, 150, 40):
                view(h, 0.)
                for i in range(12):
                    measure(.3, i%3)
                times = [[], [], []]
                signal = []
                for i in range(48):
                    draws = {}
                    for j in range(3):
                        level = (i+j)%3
                        draws[level] = measure(.07+i*.013, level)
                    times[0].append(draws[0][0])
                    signal.append(abs(draws[0][1]-draws[2][1]))
                    for j in (1, 2):
                        times[j].append(draws[j][0]-draws[0][0])
                if max(signal) < .0001:
                    raise ValueError('No centre pixel response')
                ue.log(f'BORE timing {h} hidden, dust extra, both extra ms '
                       f'{[round(statistics.median(v), 4) for v in times]} max centre delta {max(signal):.5f}')
            ue.log('BORE checked ten shots')
            return

        def take():
            c.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            if len(pixels) != width*height:
                raise ValueError('Incomplete readback')
            return pixels

        def power(pixels):
            total = sum(p.r for p in pixels)
            if not isfinite(total):
                raise ValueError('Invalid scene colour')
            return total

        if compare:
            from front_mask import barrel_pixels

            # Measure dust alone on the unlit stage. The relief, amount, shot
            # clock, instance, camera and gun stay fixed for each material pair.
            # A wide crop at 150 m still needs finite ground depth at the corners.
            ground.set_actor_scale3d(ue.Vector(210., 210., .5))
            lift = batches['Lift'][1]
            mats = [asset(path+'/M_Lift') for path in (ROOT, '/Game/Bench/Court/Front')]
            for side in ('adc', 'edp'):
                for b in tanks.values():
                    b.clear_instances()
                for _, b in batches.values():
                    b.clear_instances()
                init_shot(0., 0., 0., side, flat)
                turret = tanks[side, 'Turret']
                for h in (40, 150):
                    view(h, 0.)
                    c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_DEPTH)
                    take()
                    near = [p.r for p in take()]
                    turret.set_visibility(False)
                    far = [p.r for p in take()]
                    turret.set_visibility(True)
                    tip = barrel_pixels(near, far, width)
                    c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
                    write(0, 0., 'earth', flat, 41)
                    if power(take()) > .001:
                        raise ValueError('Expected dark unlit stage')
                    for t in (.21, .512, .838):
                        write(0, t, 'earth', flat, 41, jet=False)
                        pair = []
                        for mat in mats:
                            lift.set_material(0, mat)
                            ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
                            take()
                            pixels = take()
                            total = power(pixels)
                            peak = max(pixels[i].r for i in tip)
                            if total <= .01:
                                raise ValueError('Missing dust')
                            pair.append((total, peak))
                        ratio = pair[1][0]/pair[0][0]
                        ue.log(f'BORE pair {side} {h} {t} tip={len(tip)} ratio={ratio:.3f} '
                               f'old,new peak red on tip={pair[0][1]:.5f},{pair[1][1]:.5f}')
                        if not .7 < ratio < 1.35 or pair[1][1] > .005:
                            raise ValueError('Lost dust or obscured barrel')
            return

        for h in (40, 150):
            view(h, 0.)
            take()
            cold = power(take())
            if cold > .001:
                raise ValueError(f'Expected dark unlit stage {cold}')
            for angle in (0., -57., 65.):
                view(h, angle)
                write(0, .54, 'earth', flat, 41, jet=False)
                hot = take()
                dust = power(hot)
                if dust <= .01:
                    raise ValueError('Missing ground effect')
                if angle == 0.:
                    left = sum(p.r for i, p in enumerate(hot) if i%width < width//2)
                    blue = sum(p.b for p in hot)
                    write(0, .54, 'wet_mud', flat, 41, jet=False)
                    wet = power(take())
                    write(0, .54, 'water', flat, 41, jet=False)
                    water = power(take())
                    write(0, .54, 'snow', flat, 41, jet=False)
                    ice = take()
                    ue.log(f'BORE pigments {h} red={dust:.3f} blue={blue:.3f} '
                           f'forward={1-left/dust:.3f} wet={wet:.3f} water={water:.3f}')
                    if not (blue < dust and left < .45*dust and 0 < wet < dust and water < .001
                            and sum(p.b for p in ice) > power(ice)):
                        raise ValueError('Incorrect bearing, colour or surface response')
                write(0, .16, 'earth', flat, 41, lift=False)
                gas = power(take())
                write(0, .54, 'earth', flat, 41)
                blocker.set_actor_hidden_in_game(False)
                blocked = power(take())
                blocker.set_actor_hidden_in_game(True)
                write(0, 0., 'earth', flat, 41)
                reset = power(take())
                ue.log(f'BORE contact {h} {angle} dust={dust:.3f} gas={gas:.3f} '
                       f'blocked={blocked:.5f} reset={reset:.5f}')
                if not (dust > gas > .01 and blocked < .001 and reset < .001):
                    raise ValueError('Effect missing, visible behind opaque ground or not reset')
        # Plane rises by 8 cm per metre to the right of the gun. Compare with the same shot
        # and the slope above its highest sample. The tank stays level in this fixture.
        for _, batch in batches.values():
            batch.clear_instances()
        for batch in tanks.values():
            batch.clear_instances()
        ground.set_actor_rotation(ue.Rotator(roll=-degrees(atan(.08))), False)
        init_shot(0., 0., 0., 'edp', grade)
        for h in (40, 150):
            view(h, 0.)
            write(0, .54, 'earth', grade, 130, jet=False)
            ground.set_actor_location(ue.Vector(0., 0., -25.), False, True)
            take()
            visible = power(take())
            ground.set_actor_location(ue.Vector(0., 0., 220.), False, True)
            hidden = power(take())
            ue.log(f'BORE slope {h} shown={visible:.3f} buried={hidden:.5f}')
            if visible < 1. or hidden > .001:
                raise ValueError('Check terrain fit')
        ue.log('BORE checked tank contacts')
        if profile_folder is None:
            return
        # A test-only texture on a private copy. The shared release stays neutral.
        import json
        from muzzle_import import LIB, upload

        path = root+'/T_TestGrade'
        if LIB.does_asset_exist(path):
            raise FileExistsError('Use a clean test copy for the terrain fixture')
        atlas = upload(profile_folder, 'T_TestGrade', True, root=root)
        for batch in tanks.values():
            batch.clear_instances()
        ground.set_actor_hidden_in_game(True)
        b = batches['Lift'][1]
        mid = b.create_dynamic_material_instance(0, asset(root+'/M_Lift'))
        mid.set_texture_parameter_value('GroundAtlas', atlas)
        _, patch = component(None, 0)
        # Both sides so back-face orientation cannot conceal a failed contact test.
        indices = []
        for j in range(48):
            for i in range(48):
                a = j*49+i
                tri = [a, a+49, a+1, a+49, a+50, a+1]
                indices.extend(tri+tri[::-1])
        rows = json.loads((profile_folder/'patches.json').read_bytes())
        if len(rows) != 6 or any(len(row['height']) != 49**2 for row in rows):
            raise ValueError('Incomplete patch set')
        for row in rows:
            verts = [ue.Vector((i%49)*50.-900., (i//49)*50.-1200., 100.*z)
                     for i, z in enumerate(row['height'])]
            patch.create_mesh_section(0, verts, indices, [], [], [], [], False)
            pos, size, data = pose('Lift', .54, 'earth', 41, bed=row['header'])
            b.clear_instances()
            b.add_instance(transform(*pos, size), world_space=True)
            set_data(b, 0, data)
            ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
            result = []
            for h in (40, 150):
                view(h, 0.)
                energies = []
                for level in (-6., 0., 2.5):
                    patch.set_world_location(ue.Vector(0., 0., level*100.), False, False)
                    take()
                    energies.append(power(take()))
                free, contact, under = energies
                if not .65*free < contact <= free*1.25 or under > .001:
                    raise ValueError(f'Check patch at {row["x"]} {row["y"]} {h} {energies}')
                result.append(round(contact/free, 3))
            ue.log(f'BORE Vale {row["x"]} {row["y"]} contact/free at 40 and 150 m {result}')
        ue.log('BORE checked six patches')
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
