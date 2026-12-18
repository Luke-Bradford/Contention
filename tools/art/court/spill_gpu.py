"""Private UE 5.8 measurements on flat road, reversed grades and six Vale patches."""
import json
from math import atan, degrees, isfinite, radians, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from eject_gpu import blank_stage
from hull_fire import SLOTS as HULL_SLOTS, cue
from muzzle_gpu import R, set_data, transform
from spill_import import ATLAS, HULL, LIB, NAME, RIM, ROOT, SLOTS, asset, atlas

TEST = '/Game/Bench/Court/SpillCheck'
BODY = '/Game/Bench/Court/Combat/Wreck13/Doors/SM_'
ROAD = '/Game/Environment/Vale/M_Vale_Metalling'


def run(folder, *, timing=False):
    world, actors = blank_stage()
    rows = json.loads((folder/'sites.json').read_bytes())
    light = json.loads((folder/'hull_light.json').read_bytes())
    if len(rows)!=13 or any(len(r['bed'])!=841 for r in rows):
        raise ValueError('Incomplete grade fixture')
    if not timing:
        if LIB.does_directory_exist(TEST):
            raise FileExistsError('Run on a clean test copy')
        tex = atlas(folder, 'T_TestSpill', root=TEST)
    else:
        tex = asset(TEST+'/T_TestSpill')
    cube = asset('/Engine/BasicShapes/Cube')
    width, height = (1920, 1080) if timing else (320, 256)
    created = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind=ue.StaticMeshActor):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        if kind==ue.StaticMeshActor:
            a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return a

    def component(mesh=None, material=None, n=0):
        owner = spawn()
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent if mesh else ue.ProceduralMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        b = lib.get_associated_object(lib.get_data(handle))
        if not b:
            raise RuntimeError(str(why))
        b.set_mobility(ue.ComponentMobility.MOVABLE)
        b.set_cast_shadow(False)
        if mesh:
            b.set_static_mesh(mesh)
            b.set_num_custom_data_floats(n)
            if material.startswith(ROOT+'/'):
                mid = b.create_dynamic_material_instance(0, asset(material))
                mid.set_texture_parameter_value(ATLAS, tex)
            else:
                b.set_material(0, asset(material))
        return owner, b

    def view(h):
        grade = h==0
        pitch = 90. if grade else (42.17779 if h==40 else 52.78174)
        d = 0. if grade else 100*h/tan(radians(pitch))
        camera.set_actor_location_and_rotation(ue.Vector(0., d, 400. if grade else 100*h),
                                               ue.Rotator(pitch=-pitch, yaw=-90.), False, True)
        c.set_editor_property('fov_angle', 88. if grade else degrees(2*atan(tan(radians(25))*width/1920)))
        c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_DEPTH if grade
                              else ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)

    def read():
        c.capture_scene()
        data = R.read_render_target_raw(world, target, False)
        if len(data)!=width*height:
            raise ValueError('Readback failed')
        return [p.r for p in data]

    def add(row, x, y):
        i = film.add_instance(transform(x, y, .01*row['z'], (1., 1., 1.)))
        j = fire.add_instance(transform(x, y, .01*(row['z']+74.), (9., 9., 1.6+.01*row['span'])))
        if i!=j:
            raise ValueError('Fixture batches differ')
        return i

    def update(row, i, state):
        for batch in (film, fire):
            set_data(batch, i, row['data'][state])

    def wreck(x, y, side):
        prefix = BODY+side+'_ltv_turret_off_'
        body = spawn()
        mesh = body.static_mesh_component
        mesh.set_static_mesh(asset(prefix+'carrier'))
        # The missing right-front panel's hinge projects to the test leak.
        anchor = mesh.get_socket_location('Door_neg_front')
        if abs(anchor.y)<30.:
            raise ValueError('Missing hinge')
        body.set_actor_location(ue.Vector(x*100-anchor.x, y*100-anchor.y, 0.), False, True)
        for key in ('pos_front', 'pos_rear', 'neg_rear'):
            panel = spawn()
            panel.static_mesh_component.set_static_mesh(asset(prefix+key+'_whole'))
            panel.set_actor_location(mesh.get_socket_location('Door_'+key), False, True)
        socket = mesh.get_socket_location('Fire')
        centre, size, data, _, _ = cue((socket.x*.01, socket.y*.01, socket.z*.01), 6.5, .37, 1.,
                                       (-.17, .04), 1., light, oil=.84, bottom=0., top=11., sky=1., sun=(.6, .5))
        i = hull.add_instance(transform(*centre, size))
        set_data(hull, i, data)

    def finish():
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, v in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target).items():
            c.set_editor_property(key, v)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        skin, film = component(asset(RIM+'/SM_Rim'), ROOT+'/M_Spill', len(SLOTS))
        flame, fire = component(cube, ROOT+'/M_'+NAME, len(SLOTS))
        upper, hull = component(cube, HULL+'/M_HullFire', len(HULL_SLOTS['HullFire']))
        road = spawn()
        road.static_mesh_component.set_static_mesh(cube)
        road.static_mesh_component.set_material(0, asset(ROAD))
        road.set_actor_scale3d(ue.Vector(150., 150., .5))
        road.set_actor_location(ue.Vector(0., 0., -25.), False, True)
        if timing:
            for i, x in enumerate((0., 7., -7., -14., 14.)):
                wreck(x, 0., ('adc','edp')[i%2])
                row = rows[0 if i==0 else i+8]
                update(row, add(row, x, 0.), 'gust')
            finish()
            for h in (40, 150, 150, 40):
                view(h)
                cost = [[], []]
                for rep in range(40):
                    pair = {}
                    for step in range(3):
                        k = (rep+step)%3
                        skin.set_actor_hidden_in_game(k==0)
                        flame.set_actor_hidden_in_game(k<2)
                        start = perf_counter_ns()
                        c.capture_scene()
                        R.read_render_target_raw_pixel(world, target, width//2, height//2, False)
                        pair[k] = (perf_counter_ns()-start)*1.e-6
                    if rep>=6:
                        for k in (1, 2):
                            cost[k-1].append(pair[k]-pair[0])
                ue.log(f'SPILL five hulls {h} film and both extra ms {[round(median(a),4) for a in cost]}')
            return

        patch, surface = component()
        surface.set_material(0, asset(ROAD))
        indices = []
        for j in range(28):
            for i in range(28):
                k = 29*j+i
                tri = [k, k+29, k+1, k+29, k+30, k+1]
                indices.extend(tri+tri[::-1])
        road.set_actor_hidden_in_game(True)
        view(0)
        for row in rows:
            points = [ue.Vector((i%29-14)*25., (i//29-14)*25., z) for i, z in enumerate(row['bed'])]
            surface.create_mesh_section(0, points, indices, [], [], [], [], False)
            for batch in (film, fire):
                batch.clear_instances()
            index = add(row, 0., 0.)
            update(row, index, 'cold')
            finish()
            skin.set_actor_hidden_in_game(True)
            read()
            base = read()
            skin.set_actor_hidden_in_game(False)
            depth = read()
            changes = [(i%width-width*.5, a-b) for i, (a, b) in enumerate(zip(base, depth)) if a!=b]
            if not changes:
                raise ValueError('No oil film')
            delta = [d for _, d in changes]
            shift = sum(x for x, _ in changes)/len(changes)
            slot = row['slot']
            ue.log(f'SPILL contact {slot} pixels={len(delta)} shift={shift:.2f} delta={min(delta)}..{max(delta)}')
            if (min(delta)<0. or max(delta)>2. or len(delta)<60
                    or (slot==7 and shift<30.) or (slot==8 and shift>-30.)):
                raise ValueError('Lost grade or downhill bias')

        patch.set_actor_hidden_in_game(True)
        road.set_actor_hidden_in_game(False)
        for batch in (film, fire):
            batch.clear_instances()
        flat = rows[0]
        idx = add(flat, 0., 0.)
        for loaded in (False, True):
            if loaded:
                wreck(0., 0., 'adc')
            finish()
            for h in (40, 150):
                view(h)
                skin.set_actor_hidden_in_game(True)
                flame.set_actor_hidden_in_game(True)
                upper.set_actor_hidden_in_game(True)
                read()
                clear = read()
                skin.set_actor_hidden_in_game(False)
                flame.set_actor_hidden_in_game(False)

                def take(key):
                    update(flat, idx, key)
                    return read()

                def delta_sum(a, b):
                    return sum(abs(x-y) for x, y in zip(a, b))

                if delta_sum(clear, take('reset'))>.01:
                    raise ValueError('Spill visible before contact')
                if delta_sum(clear, take('dry_hot'))>.01:
                    raise ValueError('Flame before wetting')
                start = take('start')
                early = delta_sum(start, take('lighting'))
                wet = take('wet')
                hot = take('ignited')
                blown = take('gust')
                later = take('later')
                cold = take('cold')
                values = [delta_sum(a, b) for a, b in ((start, clear), (wet, clear), (hot, wet), (hot, blown),
                                                       (later, blown), (cold, clear), (cold, wet))]
                ue.log(f'SPILL read {loaded} {h} start wet burn wind cycle cold char '
                       f'{[round(v,3) for v in values]}')
                if not all(isfinite(v) and v>.01 for v in values) or values[0]>=values[1]:
                    raise ValueError('Missing response')
                if early<=.01 or early>=values[2]:
                    raise ValueError('No flame growth or no wet-front limit')
                ue.log(f'SPILL growing {loaded} {h} early/full={early/values[2]:.3f}')
                # Change only the addressing. The duplicate pattern sits in
                # slot 16, directly below a different grade in slot 8.
                for key, reference in (('wet', wet), ('gust', blown)):
                    override = [16., *flat['data'][key][1:]]
                    for batch in (film, fire):
                        set_data(batch, idx, override)
                    difference = delta_sum(reference, read())
                    ue.log(f'SPILL row boundary {loaded} {h} {key} difference={difference:.6f}')
                    if difference>.01*delta_sum(reference, clear):
                        raise ValueError('Footprint depends on which slot stores it')
                if take('wet')!=wet or take('cold')!=cold:
                    raise ValueError('Stale or unstable state after seek')
                if loaded:
                    upper.set_actor_hidden_in_game(False)
                    above = take('gust')
                    skin.set_actor_hidden_in_game(True)
                    flame.set_actor_hidden_in_game(True)
                    contribution = delta_sum(above, read())
                    ue.log(f'SPILL at hull {h} added={contribution:.3f}')
                    if contribution<.1 or delta_sum(above, blown)<.1:
                        raise ValueError('Missing hull or spill contribution')
                else:
                    road.set_actor_location(ue.Vector(0., 0., 210.), False, True)
                    hidden = take('gust')
                    if delta_sum(hidden, take('reset'))>.01:
                        raise ValueError('Flame visible through blocker')
                    road.set_actor_location(ue.Vector(0., 0., -25.), False, True)
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
