"""Private UE 5.8 SM6 readback. Original camera pitch, game pixel scale, no saved images."""
from math import atan, cos, degrees, isfinite, radians, sin, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from eject import BOX, CENTRE, CUES, PARAMS, SECONDS, data
from eject_import import ROOT, asset
from muzzle_gpu import R, set_data, transform


def blank_stage():
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Use a private blank stage')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    defaults = {'WorldSettings', 'Brush', 'DefaultPhysicsVolume', 'GameplayDebuggerPlayerManager'}
    seen = set()
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
        kind = actor.get_class().get_name()
        if kind not in defaults:
            raise ValueError('Test level is occupied by '+actor.get_path_name())
        if kind in seen:
            raise ValueError('Duplicate default actor in test level '+actor.get_path_name())
        seen.add(kind)
    return world, actors


def run(timing=False, *, soil=False):
    width, height = (1920, 1080) if timing else (448, 320)
    world, actors = blank_stage()
    cube = asset('/Engine/BasicShapes/Cube')
    chips = {cue: asset(ROOT+'/SM_'+cue) for cue in CUES}
    fields = {cue: asset(ROOT+'/M_'+cue) for cue in CUES}
    beds = {'road': asset('/Game/Environment/Street/M_Street_asphalt'),
            'verge': asset('/Game/Environment/Vale/M_ValeGround')}
    created = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        return a

    def batch(mesh, n):
        owner = spawn(ue.StaticMeshActor)
        owner.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        b = lib.get_associated_object(lib.get_data(handle))
        if not b:
            raise RuntimeError(str(why))
        b.set_mobility(ue.ComponentMobility.MOVABLE)
        b.set_static_mesh(mesh)
        b.set_num_custom_data_floats(n)
        b.set_cast_shadow(False)
        return owner, b

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target,
                             capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR).items():
            c.set_editor_property(key, val)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        ground = spawn(ue.StaticMeshActor)
        ground.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        ground.static_mesh_component.set_static_mesh(cube)
        ground.set_actor_scale3d(ue.Vector(150., 150., .5))
        x, y = 495., -579.1
        ground.set_actor_location(ue.Vector(x*100, y*100, -25.), False, True)
        air, bits = {}, {}
        for cue in CUES:
            air[cue] = batch(cube, len(PARAMS))
            air[cue][1].set_material(0, fields[cue])
            bits[cue] = batch(chips[cue], 2)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def view(h, angle=0.):
            pitch = 42.17779 if h == 40 else 52.78174
            d = 100*(h-1.)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(
                ue.Vector(x*100.-d*cos(radians(angle)), y*100.-d*sin(radians(angle)), 100*h),
                ue.Rotator(pitch=-pitch, yaw=angle), False, True)

        def place(cue, dx, dy, yaw):
            air[cue][1].add_instance(transform(x+dx, y+dy, CENTRE, BOX, yaw), world_space=True)
            bits[cue][1].add_instance(transform(x+dx, y+dy, 0., (1., 1., 1.), yaw), world_space=True)

        def update(cue, index, t, seed, show, amount=1., bed=1., busy=0.):
            a, b = air[cue]
            d, e = bits[cue]
            values = data(t, seed, amount, bed, busy=busy)
            set_data(b, index, values)
            set_data(e, index, values[:2])
            a.set_actor_hidden_in_game(not show or (amount == 0 and bed == 0))
            d.set_actor_hidden_in_game(not show)

        if timing:
            ground.static_mesh_component.set_material(0, beds['verge'])
            for i in range(30):
                place(CUES[i%2], (i%6-2.5)*6., (i//6-2)*6., .83*i)

            def cost(t, mode):
                start = perf_counter_ns()
                for i in range(30):
                    update(CUES[i%2], i//2, t, (i*.419)%1, mode > 0, busy=float(mode == 2))
                c.capture_scene()
                r = R.read_render_target_raw_pixel(world, target, width//2, height//2, False).r
                return (perf_counter_ns()-start)*1e-6, r

            for h in (40, 150, 150, 40):
                view(h)
                for k in range(9):
                    cost(.3, k%3)
                signal = [[], []]
                extra = [[], []]
                for i in range(45):
                    t = .04+.051*i
                    order = [(i+j)%3 for j in range(3)]
                    draws = {s: cost(t, s) for s in order}
                    for k in range(2):
                        signal[k].append(abs(draws[k+1][1]-draws[0][1]))
                        extra[k].append(draws[k+1][0]-draws[0][0])
                for k in range(2):
                    if max(signal[k]) < .001:
                        raise ValueError('Missing impact response')
                    ue.log(f'EJECT timing {h} busy={k} median {median(extra[k]):.3f} ms '
                           f'peak difference {max(extra[k]):.3f}')
            return

        def take():
            c.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            if len(pixels) != width*height:
                raise ValueError('Missing readback')
            values = [p.r+.6*p.g+.25*p.b for p in pixels]
            if not isfinite(sum(values)):
                raise ValueError('Invalid readback')
            return values

        def difference(a, b):
            return sum(abs(u-v) for u, v in zip(a, b))

        if soil:
            # Reproduce the four accepted positions in the Vale field pattern.
            # Suppress fragments, then set Light to zero. Dividing the result
            # by the bare ground isolates opacity even on mottled grass.
            pts = ((0., 0.), (-6.6, -6.2), (2.72, 3.04), (-2.9, -2.8))
            cue = 'verge'
            ground.static_mesh_component.set_material(0, beds[cue])
            bits[cue][0].set_actor_hidden_in_game(True)
            air[cue][0].set_actor_hidden_in_game(True)
            view(150, -90.)
            take()
            grass = take()
            pitch = radians(52.78174)
            scale = tan(radians(25.))/960.
            forward = 149./tan(pitch)

            def disk(dx, dy, radius, inner=0.):
                indices = []
                for row in range(height):
                    v = scale*(height*.5-row-.5)
                    depth = 150./(sin(pitch)-cos(pitch)*v)
                    ry = forward-(cos(pitch)+sin(pitch)*v)*depth-dy
                    if abs(ry) > radius:
                        continue
                    for col in range(width):
                        rx = scale*(col+.5-width*.5)*depth-dx
                        if inner**2 <= rx*rx+ry*ry <= radius**2:
                            indices.append(row*width+col)
                if not indices or min(grass[i] for i in indices) < .001:
                    raise ValueError('Check the receiver and camera')
                return indices

            def bed_pass(n, seed, light):
                for i in range(n):
                    set_data(air[cue][1], i, data(SECONDS, (seed+.3191*i)%1., light=light))
                return take()

            place(cue, 0., 0., .892)
            air[cue][0].set_actor_hidden_in_game(False)
            black = bed_pass(1, .341036, 0.)
            lit = bed_pass(1, .341036, 1.)
            lip = disk(0., 0., 1.55, 1.18)
            weight = sum(1.-black[i]/grass[i] for i in lip)
            tone = sum(lit[i]-black[i] for i in lip)/max(.001, weight)
            if weight < .5*len(lip) or not .003 < tone < .045:
                raise ValueError(f'Check soil around the crater lip {weight/len(lip)} {tone}')

            for i, (dx, dy) in enumerate(pts[1:], 1):
                place(cue, dx, dy, .892+.723*i)
            gaps = [disk((pts[a][0]+pts[b][0])*.5, (pts[a][1]+pts[b][1])*.5, .45)
                    for a, b in ((1, 3), (3, 0), (0, 2))]
            samples = []
            for j in range(6):
                black = bed_pass(4, j*.117, 0.)
                for region in gaps:
                    samples.append(sum(1.-black[i]/grass[i] for i in region)/len(region))
            cover = sum(samples)/len(samples)
            ue.log(f'EJECT soil lip {weight/len(lip):.3f} tone {tone:.4f} gap cover {cover:.3f}')
            if not 0. < cover < .50 or max(samples) > .75:
                raise ValueError('Check for missing marks or joined beds')
            return

        profile = {}
        for cue in CUES:
            ground.static_mesh_component.set_material(0, beds[cue])
            place(cue, 0., 0., .68)
            ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
            for h in (40, 150):
                view(h, 25.)
                update(cue, 0, 0., .23, False)
                take()
                base = take()

                def draw(t, amount=1., bed=1., seed=.23, busy=0.):
                    update(cue, 0, t, seed, True, amount, bed, busy)
                    return take()

                start = draw(0.)
                hit = draw(.32)
                grains = draw(.32, 0., 0.)
                cloud = draw(.32, 1., 0.)
                changed = draw(.32, 1., 0., .74)
                cheap = draw(.32, 1., 0., busy=1.)
                err = difference(cloud, cheap)/max(.001, difference(grains, cloud))
                ue.log(f'EJECT {cue} {h} busy relative delta {err:.4f}')
                down = draw(SECONDS, 0., 0.)
                cold = draw(SECONDS)
                still = draw(SECONDS+18.)
                update(cue, 0, 0., .23, False)
                off = take()
                # Raise the road above the whole effect. Both layers must disappear.
                ground.set_actor_location(ue.Vector(x*100, y*100, 800.), False, True)
                blocker = take()
                covered = draw(.32)
                ground.set_actor_location(ue.Vector(x*100, y*100, -25.), False, True)
                if difference(blocker, covered) > .001:
                    raise ValueError('Effect showed through solid geometry')
                if h == 40:
                    ground.set_actor_hidden_in_game(True)
                    sun.set_actor_rotation(ue.Rotator(pitch=-85., yaw=37.), False)
                    above = sum(draw(SECONDS, 0., 0.))
                    sun.set_actor_rotation(ue.Rotator(pitch=85., yaw=37.), False)
                    below = sum(draw(SECONDS, 0., 0.))
                    sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
                    # Side-on diagnostic at .32 s. Record the centre of the dust distribution
                    # and top occupied fragment row, separately, with no ground under either.
                    camera.set_actor_location_and_rotation(ue.Vector(100*x-5500., 100*y, 350.),
                                                           ue.Rotator(), False, True)
                    parts = draw(.32, 0., 0.)
                    update(cue, 0, .32, .23, True, bed=0.)
                    bits[cue][0].set_actor_hidden_in_game(True)
                    dust = take()
                    if sum(dust) <= 0. or max(parts) <= .001:
                        raise ValueError('Empty height probe')
                    centre = sum(v*(height/2-(j//width+.5)) for j, v in enumerate(dust))/sum(dust)
                    peak = height/2-next(j//width for j, v in enumerate(parts) if v > .001)
                    profile[cue] = centre, peak
                    ue.log(f'EJECT {cue} side dust centre and highest chip in px {centre:.2f} {peak:.2f}')
                    ground.set_actor_hidden_in_game(False)
                    ue.log(f'EJECT {cue} landed light from above {above:.3f}, below {below:.3f}')
                    if above <= max(.01, below):
                        raise ValueError('Check fragment normals')
                update(cue, 0, 0., .23, False)
                signals = (difference(start, base), difference(off, base), difference(cold, still),
                           difference(base, hit), difference(grains, cloud), difference(changed, cloud),
                           difference(grains, base), difference(down, base), difference(down, cold),
                           difference(grains, down))
                ue.log(f'EJECT {cue} {h} reset hidden stable hit cloud seed flight landed bed moved '
                       f'{[round(v, 4) for v in signals]}')
                if max(signals[:3]) > .001 or min(signals[3:]) <= .01:
                    raise ValueError('Check motion, retention and reset')
            air[cue][1].clear_instances()
            bits[cue][1].clear_instances()
        if any(a >= b for a, b in zip(profile['road'], profile['verge'])):
            raise ValueError('Soil should rise above asphalt')
        ue.log('EJECT checked both surfaces')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
