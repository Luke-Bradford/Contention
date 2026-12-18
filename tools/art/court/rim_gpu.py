"""Private UE grade contact and game-scale visibility checks, no saved images."""
import json
from math import atan, cos, degrees, radians, sin, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

from eject_gpu import blank_stage
from muzzle_gpu import R, set_data, transform
from muzzle_import import upload
from rim_import import GRADE, LIB, ROOT, SLOTS, asset



def benchmark(world, camera, target, ground, bench, old):
    """Pre-populated 50 by 40 patch, both sizes. Includes the synchronous readback."""
    owner, rim = bench
    camera.capture_component2d.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
    camera.capture_component2d.set_editor_property('fov_angle', 50.)
    ground.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
    ground.static_mesh_component.set_static_mesh(asset('/Engine/BasicShapes/Cube'))
    ground.static_mesh_component.set_material(0, asset('/Game/Environment/Vale/M_ValeGround'))
    ground.set_actor_scale3d(ue.Vector(500., 500., .5))
    ground.set_actor_location(ue.Vector(0., 0., -25.), False, True)
    for index in range(2000):
        i, j = divmod(index, 50)
        x, y = (i-20)*6., (j-25)*6.
        large = (i+j)%2
        scale = .5 if not large else 1.
        f = .8 if large else .72
        yaw = index*1.89
        old[large][1].add_instance(transform(x, y, -.03, (f,f,f), yaw))
        k = rim.add_instance(transform(x, y, 0., (scale,scale,1.)))
        set_data(rim, k, [index, 400 if large else 180, 0., 0., cos(yaw), sin(yaw), (i+j//2)%4, 0., 0., 1.])
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

    def cost(mode):
        for previous, _ in old:
            previous.set_actor_hidden_in_game(mode!=1)
        owner.set_actor_hidden_in_game(mode!=2)
        start = perf_counter_ns()
        camera.capture_component2d.capture_scene()
        red = R.read_render_target_raw_pixel(world, target, 960, 540, False).r
        return (perf_counter_ns()-start)*1.e-6, red

    for h, pitch in ((40,42.17779), (150,52.78174)):
        camera.set_actor_location_and_rotation(
            ue.Vector(-100*h/tan(radians(pitch)), 0., 100*h), ue.Rotator(pitch=-pitch), False, True)
        samples = [[], [], []]
        for rep in range(25):
            for step in range(3):
                mode = (rep+step)%3
                elapsed, value = cost(mode)
                if rep>=4:
                    samples[mode].append((elapsed,value))
        timings = [round(median(t for t, _ in row), 3) for row in samples]
        centres = [round(median(v for _, v in row), 5) for row in samples]
        ue.log(f'RIM timing {h} median ms {timings} red {centres}')
        if centres[0]==centres[2]:
            raise ValueError('No cost sample at the crater')


def run(folder, *, timing=False):
    world, actors = blank_stage()
    scratch = '/Game/Bench/Court/RimTest'
    mesh = asset(ROOT+'/SM_Rim')
    if not timing and LIB.does_directory_exist(scratch):
        raise FileExistsError('Use a private stage without previous test inputs')
    points, faces = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)[:2]
    diagonals = []
    for i in range(0, len(faces), 3):
        vs = [points[faces[i+j]] for j in range(3)]
        for a, b in zip(vs, vs[1:]+vs[:1]):
            if abs(a.x-b.x)>1. and abs(a.y-b.y)>1.:
                diagonals.append((a.x-b.x)*(a.y-b.y))
    if len(points)!=841 or len(diagonals)!=1568 or max(abs(d+625.) for d in diagonals)>.1:
        raise ValueError('Wrong terrain split')
    ue.log(f'RIM grid {len(points)} diagonal {len(diagonals)} {min(diagonals)} {max(diagonals)}')
    beds = [asset('/Game/Environment/Vale/M_Vale'+name) for name in ('Ground', '_Metalling')]
    created = []
    width = 224
    target = (R.create_render_target2d(world, 1920, 1080) if timing else
              R.create_render_target2d(world, width, width, ue.TextureRenderTargetFormat.RTF_RGBA32F))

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
        for k, v in dict(capture_every_frame=False, capture_on_movement=False,
                         texture_target=target).items():
            c.set_editor_property(k, v)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        _, patch = component(None, 0)
        owner, rim = component(mesh, len(SLOTS))
        legacy = [component(asset('/Game/Bench/Court/Combat/Craters/SM_crater_'+name), 0)
                  for name in ('medium', 'large')]
        if timing:
            benchmark(world, camera, target, spawn(ue.StaticMeshActor), (owner,rim), legacy)
            return
        rows = json.loads((folder/'sites.json').read_text(encoding='utf8'))
        if len(rows)!=18:
            raise ValueError('Expected three damage states per patch')
        mid = rim.create_dynamic_material_instance(0, asset(ROOT+'/M_Rim'))
        tex = upload(folder, 'T_TestRim', True, root=scratch)
        mid.set_texture_parameter_value(GRADE, tex)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
        indices = []
        for y in range(40):
            for x in range(40):
                k = 41*y+x
                f = [k, k+41, k+1, k+41, k+42, k+1]
                indices.extend(f+f[::-1])
        mid_pixel = (width-1)*.5
        core = [i for i in range(width**2) if (i%width-mid_pixel)**2+(i//width-mid_pixel)**2<=9.]

        def take(h=0):
            pitch = {0:90., 40:42.17779, 150:52.78174}[h]
            d = 100*h/tan(radians(pitch))
            fov = degrees(2*atan(tan(radians(25))*width/1920)) if h else 34.
            c.set_editor_property('fov_angle', fov)
            c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR
                                  if h else ue.SceneCaptureSource.SCS_SCENE_DEPTH)
            camera.set_actor_location_and_rotation(ue.Vector(9.-d, -6., h*100. if h else 900.),
                                                   ue.Rotator(pitch=-pitch), False, True)
            c.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            if len(pixels)!=width**2:
                raise ValueError('Incomplete readback')
            return [(p.r+p.g+p.b)/3. if h else p.r for p in pixels]

        depth = []
        results = {(h, big, bed):[] for h in (40, 150) for big in (True, False) for bed in (0, 1)}
        for index, row in enumerate(rows):
            data = list(row['data'])
            big = data[1]==400
            s = 1. if big else .5
            old_owner, old = legacy[int(big)]
            factor = .8 if big else .72
            old.clear_instances()
            old.add_instance(transform(.09, -.06, row['old']*.01, (factor,)*3))
            old_owner.set_actor_hidden_in_game(True)
            verts = [ue.Vector((i%41-20)*25., (i//41-20)*25., z) for i,z in enumerate(row['ground'])]
            uv = [ue.Vector2D(v.x*.002, v.y*.002) for v in verts]
            patch.create_mesh_section(0, verts, indices, [], uv, [], [], False)
            patch.set_material(0, beds[0])
            rim.clear_instances()
            rim.add_instance(transform(0., 0., row['z']*.01, (s,s,1.)))
            set_data(rim, 0, data)
            owner.set_actor_hidden_in_game(True)
            bare = take()
            old_owner.set_actor_hidden_in_game(False)
            before = take()
            old_owner.set_actor_hidden_in_game(True)
            owner.set_actor_hidden_in_game(False)
            old_gap = median(bare[i]-before[i] for i in core)
            for bed in (0, 1):
                patch.set_material(0, beds[bed])
                data[6] = row['data'][6]+2*bed
                set_data(rim, 0, data)
                gap = [a-b for a, b in zip(bare, take(), strict=True)]
                centre = median(gap[i] for i in core)
                depth.append((old_gap, centre, max(gap)))
                ue.log(f'RIM {index} bed {bed} old {old_gap:.2f} new {centre:.2f} max {max(gap):.2f}')
                for distance in (40, 150):
                    def draw(cut, wet=0., park=False):
                        values = data.copy()
                        values[6], values[8] = cut, wet
                        if park:
                            values[1] = 0.
                        set_data(rim, 0, values)
                        return take(distance)

                    cut = data[6]
                    owner.set_actor_hidden_in_game(True)
                    blank = take(distance)
                    owner.set_actor_hidden_in_game(False)
                    live = draw(cut)
                    other = draw((cut+2)%4)
                    damp = draw(cut, 1.)
                    parked = draw(cut, park=True)
                    rim.clear_instances()
                    take(150 if distance==40 else 40)
                    rim.add_instance(transform(0., 0., row['z']*.01, (s,s,1.)))
                    restored = draw(cut)

                    def changed(a, b):
                        return sum(abs(i-j)>.01 for i, j in zip(a, b))

                    results[distance, big, bed].append((changed(live, blank), changed(live, other),
                                                        changed(live, damp), changed(blank, parked),
                                                        changed(live, restored)))
        for key, block in results.items():
            low = tuple(map(min, zip(*block)))
            high = tuple(map(max, zip(*block)))
            ue.log(f'RIM scale {key} min {low} max {high}')
        if any(not (old_gap>0. and .45<=centre<2.1 and 3.<peak<=39.) for old_gap, centre, peak in depth):
            raise ValueError('Core bridge or missing lip')
        for (distance, big, _), block in results.items():
            minimum = (1000 if distance==40 else 100)*(4 if big else 1)
            for visible, split, wet, hidden, returned in block:
                if min(visible, split, wet)<minimum or hidden or returned:
                    raise ValueError('Lost surface response or incorrect lifetime')
    finally:
        for a in reversed(created):
            actors.destroy_actor(a)
        R.release_render_target2d(target)
