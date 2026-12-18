"""Private UE 5.8 D3D12 paired timing and in-memory brightness checks."""
from math import isfinite, radians, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

import column_import as column
from column_import import BASE, INPUTS, NAME
from muzzle_gpu import R, set_data, transform
from ruin_fire_import import asset
from plume_import import PLUME


def growth_check():
    """Create a fine-step reference only in a fresh, disposable test project."""
    name = 'M_PlumeProbe'
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled') or column.LIB.does_asset_exist(BASE+'/'+name):
        raise ValueError('Use a fresh blank stage for the probe')
    fine = 'int count = (int)ceil(span/.17);\n'+column.UNIFORM
    program = column.RAY + fine + column.SHADE + column.FINISH + column.RESULT
    column.make(asset(BASE+'/'+column.FIELD), name, program)
    compare(reference=name)


def compare(timing=False, reference=None):
    """Measure paired 1080p cost, or compare visible linear red on a smaller target."""
    width, height = (1920, 1080) if timing else (320, 180)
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
                             fov_angle=50., texture_target=target).items():
            c.set_editor_property(key, val)

        c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        cube = asset('/Engine/BasicShapes/Cube')
        batches = []
        names = (NAME, PLUME, reference) if reference else (NAME, PLUME)
        for name in names:
            owner, batch = component(cube, len(INPUTS))
            batch.set_material(0, asset(BASE+'/'+name))
            batches.append((owner, batch))
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def view(h):
            pitch = 42.17779 if h == 40 else 52.78174
            distance = 100*(h-1)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(ue.Vector(0., distance, 100*h),
                                                   ue.Rotator(pitch=-pitch, yaw=-90.), False, True)

        def select(index):
            for j, (actor, _) in enumerate(batches):
                actor.set_actor_hidden_in_game(j != index)

        if timing:
            for _, b in batches:
                for i in range(15):
                    xy = (i%5-2)*7.2, (i//5-1)*7.2
                    b.add_instance(transform(*xy, 17., (18., 18., 32.)), world_space=True)

            def measure(step, mode):
                select(mode)
                start = perf_counter_ns()
                if mode >= 0:
                    for i in range(15):
                        values = ((step/128.+.157*i)%1, .8, 1., 0., 0., .4, .3, 1., .8, 0., 32.)
                        set_data(batches[mode][1], i, values)
                c.capture_scene()
                r = R.read_render_target_raw_pixel(world, target, width//2, height//2, False).r
                return (perf_counter_ns()-start)*1.e-6, r

            for h in (40, 150, 150, 40):
                view(h)
                for i in range(12):
                    measure(10, i%3-1)
                times = [[], [], []]
                signal = [[], [], []]
                for i in range(48):
                    results = {}
                    for j in range(3):
                        k = (i+j)%3
                        results[k] = measure(i, k-1)
                    for j in range(3):
                        times[j].append(results[j][0]-(results[0][0] if j else 0.))
                        signal[j].append(results[j][1])
                peaks = [max(v) for v in signal]
                if (peaks[0] > .0001 or min(peaks[1:]) < .001
                        or not all(isfinite(v) for group in signal for v in group)):
                    raise ValueError(f'Check visibility at {h} m {peaks}')
                ue.log(f'DRAFT {h} m hidden ms then extra old and new ms {[round(median(v), 4) for v in times]}')
        else:
            def read(index):
                select(index)
                c.capture_scene()
                pixels = R.read_render_target_raw(world, target, False)
                if len(pixels) != width*height:
                    raise ValueError('Incomplete GPU readback')
                return [p.r for p in pixels]

            if reference:
                for h in (40, 150):
                    view(h)
                    change = [0., 0.]
                    for lean, cycle, end in ((0., .05, 6.), (.25, .265, 9.), (.5, .72, 12.),
                                             (1.25, .88, 15.), (.12, .15, 16.)):
                        pose = transform(16*lean, 0., 17., (18.+32*lean, 18., 32.))
                        for _, batch in batches:
                            batch.clear_instances()
                            batch.add_instance(pose, world_space=True)
                        frames = []
                        for lift in (0., .08):
                            for _, batch in batches:
                                values = (cycle, .95, 1., 0., lean, .4, .3, 1., .9, 0., end+lift)
                                set_data(batch, 0, values)
                            frames.append([read(i) for i in range(3)])
                        before, after = frames
                        if not all(sum(pixels) > .01 for frame in frames for pixels in frame):
                            raise ValueError(f'No reference at {h} m lean {lean}')
                        for i in range(2):
                            pixels = zip(after[i], before[i], after[2], before[2])
                            change[i] += sum(abs((a-b)-(c1-d)) for a, b, c1, d in pixels)
                    if not 0 <= change[1] < change[0] or not all(map(isfinite, change)):
                        raise ValueError(f'Expected lower growth error at {h} m, got {change}')
                    ue.log(f'DRAFT {h} m growth error {change}')
                ue.log('DRAFT checked growth')
                return

            for h in (40, 150):
                view(h)
                for lean, cycle, start, end in ((0., .125, 0., 32.), (.72, .29, 0., 32.), (1.25, .94, 0., 32.),
                                                (.13, .05, 0., 4.), (.7, .91, 17., 32.)):
                    for _, batch in batches:
                        batch.clear_instances()
                        pose = transform(16*lean, 0., 17., (18.+32*lean, 18., 32.))
                        batch.add_instance(pose, world_space=True)
                        set_data(batch, 0, (cycle, .95, 1., 0., lean, .4, .3, 1., .9, start, end))
                    a, b = read(0), read(1)
                    total = sum(a)
                    if not isfinite(total) or total <= .01:
                        raise ValueError(f'No reference at {h} m lean {lean}')
                    delta = sum(abs(u-v) for u, v in zip(a, b))/total
                    ue.log(f'DRAFT {h} m lean {lean} start {start} end {end} relative change {delta:.5f}')
                    if not 0. <= delta <= .08:
                        raise ValueError(f'Plume changed at {h} m lean {lean}')
        ue.log(f'DRAFT checked timing={timing}')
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
