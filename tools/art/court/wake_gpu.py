"""Offscreen extinction and overlap checks using copied #1062 assets in a blank UE 5.8 project."""
from math import atan, cos, degrees, radians, sin, tan
from statistics import mean, median, pstdev
from time import perf_counter_ns

import unreal as ue

from muzzle_gpu import R, set_data
from ruin_fire_import import MEL, PROP, TOOLS, asset
from wake_import import ROOT
from wake_line import line


def run(timing=False):
    width, height = (1920, 1080) if timing else (768, 256)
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

    def component(mesh):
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
        batch.set_num_custom_data_floats(6)
        batch.set_cast_shadow(False)
        return owner, batch

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target).items():
            c.set_editor_property(key, val)

        c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        plane = asset('/Engine/BasicShapes/Plane')
        mats = (asset('/Game/Vfx/M_VfxPuff'), asset(ROOT+'/M_Wake'))
        if not isinstance(plane, ue.StaticMesh) or not all(isinstance(m, ue.Material) for m in mats):
            raise ValueError('Wrong test assets')
        _, batch = component(plane)
        # A flat emissive backing in an unlit level. One minus red measures coverage.
        meter = 'M_LoadTest' if timing else 'M_Meter'
        e = TOOLS.create_asset(meter, '/Game/Bench', ue.Material, ue.MaterialFactoryNew())
        e.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
        e.set_editor_property('two_sided', True)
        value = MEL.create_material_expression(e, ue.MaterialExpressionConstant, -350, 0)
        value.set_editor_property('r', 1.)
        if not MEL.connect_material_property(value, '', PROP.MP_EMISSIVE_COLOR):
            raise ValueError('Missing test backdrop')
        MEL.recompile_material(e)
        backdrop = spawn(ue.StaticMeshActor)
        q = backdrop.static_mesh_component
        q.set_mobility(ue.ComponentMobility.MOVABLE)
        q.set_static_mesh(plane)
        q.set_material(0, e)
        backdrop.set_actor_scale3d(ue.Vector(150., 150., 1.))

        def measure(metre=None):
            c.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            if len(pixels) != width*height:
                raise ValueError('Incomplete readback')
            columns = [0.]*width
            edge = -1
            peak = 0.
            for k, p in enumerate(pixels):
                alpha = 1.-p.r
                if not -.005 <= alpha <= 1.005:
                    raise ValueError('Check stage exposure')
                columns[k % width] += alpha
                peak = max(peak, alpha)
                if alpha > .05 and k % width > edge:
                    edge = k % width
            if metre:
                if edge == -1:
                    raise ValueError('No trail behind motor')
                return (width*.5-.5-edge)/metre
            core = columns[width//6:5*width//6]
            avg = mean(core)
            if avg < .001:
                return avg, 0., 0., peak
            return avg, pstdev(core)/avg, min(core)/avg, peak

        def view(h, centre, depth):
            pitch = radians(42.17779 if h == 40 else 52.78174)
            dist_m = (h-1.)/sin(pitch)
            facing = ue.Vector(0., cos(pitch), sin(pitch))
            eye = centre+facing*(100.*dist_m)
            camera.set_actor_location_and_rotation(
                eye, ue.Rotator(pitch=-degrees(pitch), yaw=-90.), False, True)
            backdrop.set_actor_location_and_rotation(
                centre+facing*(depth*100.), ue.Rotator(roll=90.-degrees(pitch)), False, True)
            return eye, pitch, 960./(dist_m*tan(radians(25)))

        def add_row(target_batch, eye, pitch, age, wake, offset, seed, hz=0, interpolate=False):
            # Rotate in the screen plane, then tip the local normal towards the eye.
            a = (pitch-radians(90.))*.5
            relative = (eye-offset)*.01
            xyz = (relative.x, relative.y, relative.z)
            for pos, length, cross, angle, data in line(xyz, pitch, age, wake, seed=seed, hz=hz, interpolate=interpolate):
                b = -.5*angle
                rot = ue.Quat(sin(a)*cos(b), -sin(a)*sin(b), cos(a)*sin(b), cos(a)*cos(b))
                xf = ue.Transform(location=ue.Vector(*pos)*100.+offset, scale=ue.Vector(length, cross, 1.))
                xf.set_editor_property('rotation', rot)
                i = target_batch.add_instance(xf, world_space=True)
                set_data(target_batch, i, data)

        if timing:
            _, second = component(plane)
            sun = spawn(ue.DirectionalLight)
            lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
            lamp.set_cast_shadows(False)
            lamp.set_editor_property('intensity', 6.)
            sun.set_actor_rotation(ue.Rotator(pitch=-34., yaw=140.), False)

            def show(mode):
                batch.set_visibility(mode == 1)
                second.set_visibility(mode == 2)
                start = perf_counter_ns()
                c.capture_scene()
                p = R.read_render_target_raw_pixel(world, target, width//2, height//2, False)
                return (perf_counter_ns()-start)*1e-6, p.r

            for h in (40, 150):
                eye, pitch, _ = view(h, ue.Vector(0., 0., 100.), -35.)
                for j, group in enumerate((batch, second)):
                    group.clear_instances()
                    group.set_material(0, mats[j])
                    for k in range(8):
                        age = .5+.65*k
                        delta = ue.Vector(0., 500.*(k-3)-170*age, -15*age)
                        add_row(group, eye, pitch, age, bool(j), delta, 916+97*k)
                    if group.get_instance_count() != 512:
                        raise ValueError('Missing instances')
                ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
                for i in range(24):
                    show(i % 3)
                for _ in range(3):
                    samples = [[], [], []]
                    for i in range(48):
                        row = {}
                        for j in range(3):
                            mode = (i+j) % 3
                            row[mode] = show(mode)
                        if len({value[1] for value in row.values()}) != 3:
                            raise ValueError('Missing centre response')
                        for series, (a, b) in zip(samples, ((1, 0), (2, 0), (2, 1)), strict=True):
                            series.append(row[a][0]-row[b][0])
                    ue.log(f'WAKE perf {h} old new new-minus-old {[round(median(x), 4) for x in samples]}')
            ue.log('WAKE checked 512')
            return

        def draw(h, age, wake, depth=-12., hz=0, interpolate=False):
            eye, pitch, px = view(h, ue.Vector(0., 170.*age, 100.+15.*age), depth)
            batch.clear_instances()
            batch.set_material(0, mats[int(wake)])
            add_row(batch, eye, pitch, age, wake, ue.Vector(), 916, hz, interpolate)
            return measure(px) if age == 0. else measure()

        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
        for h in (40, 150):
            for wake in (False, True):
                draw(h, .5, wake)
                gaps = draw(h, 0., wake)
                rows = [draw(h, age, wake) for age in (.5, 2., 5., 8.)]
                ue.log(f'WAKE {h} new={wake} gap={gaps:.3f}m mass scatter floor peak '
                       f'{[tuple(round(x, 3) for x in row) for row in rows]}')
                if min(row[0] for row in rows) < .01:
                    raise ValueError('Missing smoke')
                if not wake:
                    original = gaps
                else:
                    if not 0. < gaps < original:
                        raise ValueError('Check motor timing')
                    for hz in (30, 60):
                        late = draw(h, 0., True, hz=hz)
                        same = draw(h, 0., True, hz=hz, interpolate=True)
                        ue.log(f'WAKE guided {h} Hz={hz} stamped={late:.3f} same-frame={same:.3f}')
                        if not same < late or abs(same-gaps) > .1:
                            raise ValueError('Check guided crossing time')
                    if min(row[2] for row in rows[:2]) < .01:
                        raise ValueError('Break in a fresh trail')
                    if rows[-1][0] >= rows[1][0]:
                        raise ValueError('Trail did not thin')
                    if max(draw(h, .5, True, 3.)[3], draw(h, 13., True)[3]) > .001:
                        raise ValueError('Trail through wall or stale instances')
        ue.log('WAKE checked both cameras')
    finally:
        for actor in reversed(created):
            try:
                if not actors.destroy_actor(actor):
                    ue.log_error('Wake actor cleanup failed')
            except Exception as exc:
                ue.log_error(str(exc))
        try:
            R.release_render_target2d(target)
        except Exception as exc:
            ue.log_error(str(exc))
