"""Private UE D3D12 readback with installed roof meshes. Uses a transient level and no image files."""
from math import atan, cos, degrees, isfinite, radians, sin, tan

import unreal as ue

from gable import PARAMS, ROOFS, box, check_offset
from gable_import import ROOT, asset
from muzzle_gpu import R, set_data, transform


def kit_mesh(piece):
    return asset(f'/Game/Environment/Ruins/Pieces/{piece}/{piece}/StaticMeshes/SM_{piece}')


def check_sources(folder):
    """Re-probe the installed UE geometry at the fuel points, including the mirrored take."""
    import json

    contacts = json.loads((folder/'gable.json').read_bytes())['contacts']
    errors = []
    for piece in ROOFS:
        mesh = kit_mesh(piece)
        if mesh.get_num_lods() != 3:
            raise ValueError(f'{piece} expected 3 LODs, got {mesh.get_num_lods()}')
        for lod in range(3):
            vertices, ix = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, lod, 0)[:2]
            xyz = [(v.x*.01, v.y*.01, v.z*.01) for v in vertices]
            points = [q for row in contacts[piece]['sources_m'] for q in row]
            for index, (x, y, z) in enumerate(points):
                top = -float('inf')
                for i in range(0, len(ix), 3):
                    a, b, c = (xyz[ix[i+j]] for j in range(3))
                    ux, uy = b[0]-a[0], b[1]-a[1]
                    vx, vy = c[0]-a[0], c[1]-a[1]
                    det = ux*vy-vx*uy
                    if abs(det) < 1e-10:
                        continue
                    s = ((x-a[0])*vy-(y-a[1])*vx)/det
                    t = ((y-a[1])*ux-(x-a[0])*uy)/det
                    if min(s, t, 1-s-t) >= 0:
                        top = max(top, a[2]+s*(b[2]-a[2])+t*(c[2]-a[2]))
                try:
                    check_offset(z-top)
                except ValueError as exc:
                    raise ValueError(f'{piece} LOD {lod} point {index} at {(x, y, z)}: {exc}') from exc
                errors.append(z-top)
    if len(errors) != 216:
        raise ValueError('Incomplete roof contact check')
    ue.log(f'GABLE {len(errors)} fuel contacts, offsets {min(errors):.4f} to {max(errors):.4f} m')


def run(folder, compare=False):
    width, height = 384, 256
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
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target).items():
            c.set_editor_property(key, val)

        c.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        cube = asset('/Engine/BasicShapes/Cube')
        _, fire = component(cube, len(PARAMS))
        fire.set_material(0, asset(ROOT+'/M_Gable'))
        _, smoke = component(cube, 11)
        smoke.set_material(0, asset('/Game/Bench/Court/RoofSmoke/M_RoofSmoke'))
        smoke.add_instance(transform(0., 0., 17., (18., 18., 32.)), world_space=True)
        set_data(smoke, 0, (.29, 0., 1., 0., 0., .4, .3, 1., .8, 0., 32.))
        pieces = {p: component(kit_mesh(p), 0) for p in ROOFS}
        shell, wall = component(kit_mesh('r14_brick_wall_4m_2f_crest_a'), 0)
        wall.add_instance(transform(-1.16, 2.15, 0., (1., 1., 1.)), world_space=True)
        shell.set_actor_hidden_in_game(True)
        lid, top = component(cube, 0)
        top.add_instance(transform(0., 0., 5., (24., 24., .5)), world_space=True)
        lid.set_actor_hidden_in_game(True)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        check_sources(folder)
        if compare:
            from flare_build import NEW, verify
            from flare_gpu import compare_fire, compare_smoke
            verify()
            smoke.set_material(0, asset(NEW+'/M_RoofPlume'))
            ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def view(h, angle):
            pitch = 42.17779 if h == 40 else 52.78174
            d = 100*(h-1.)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(
                ue.Vector(-d*sin(radians(angle)), d*cos(radians(angle)), 100*h),
                ue.Rotator(pitch=-pitch, yaw=angle-90.), False, True)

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

        for tile, name in enumerate(ROOFS):
            centre, extent = box(name)
            yaw = .83*tile-.65
            scale = (1.16, .93, .89)
            base = .9 if tile < 3 else .86
            owner, mesh = pieces[name]
            mesh.add_instance(transform(0., 0., base, scale, yaw), world_space=True)
            x, y, z = (s*q for s, q in zip(scale, centre))
            dims = tuple(s*q for s, q in zip(scale, extent))
            slot = fire.add_instance(transform(x*cos(yaw)-y*sin(yaw), x*sin(yaw)+y*cos(yaw), base+z, dims, yaw),
                                     world_space=True)

            def draw(cycle, gain):
                set_data(fire, slot, (cycle, gain, tile % 2, tile))
                return power(take())

            for h in (40, 150):
                view(h, 17.*tile)
                if compare:
                    compare_fire(take, fire, slot, tile, h)
                draw(.27, 0.)
                cold = draw(.27, 0.)
                bright = draw(.27, 1.)
                changed = draw(.55, 1.)
                reset = draw(.55, 0.)
                owner.set_actor_hidden_in_game(True)
                bare = draw(.27, 1.)
                owner.set_actor_hidden_in_game(False)
                lid.set_actor_hidden_in_game(False)
                blocked = draw(.27, 1.)
                lid.set_actor_hidden_in_game(True)
                ue.log(f'GABLE {name} {h} cold hot next off bare hidden '
                       f'{[round(q, 4) for q in (cold, bright, changed, reset, bare, blocked)]}')
                if (max(cold, reset, blocked) > .001 or min(bright, changed) <= 1.
                        or abs(bright-changed) < .01 or bare <= bright):
                    raise ValueError('Check depth, frame animation or stage gating')
                if tile == 1:
                    view(h, 0.)
                    exposed = draw(.27, 1.)
                    shell.set_actor_hidden_in_game(False)
                    inside = draw(.27, 1.)
                    ue.log(f'GABLE {h} without and behind brick wall {exposed:.4f} {inside:.4f}')
                    if not .05*exposed < inside < .95*exposed:
                        raise ValueError('Expected partial wall occlusion')
                    shell.set_actor_hidden_in_game(True)
                    view(h, 17.*tile)
                    set_data(smoke, 0, (.29, .86, 1., 0., 0., .4, .3, 1., .8, 0., 32.))
                    column = draw(.27, 0.)
                    both = draw(.27, 1.)
                    ue.log(f'GABLE {h} column {column:.4f}, fire and smoke {both:.4f}')
                    if column <= .01 or both <= column:
                        raise ValueError('No smoke or over-occluded fire')
                    set_data(smoke, 0, (.29, 0., 1., 0., 0., .4, .3, 1., .8, 0., 32.))
            mesh.clear_instances()
            fire.clear_instances()
        if compare:
            for h in (40, 150):
                view(h, 0.)
                compare_smoke(take, smoke, h)
        ue.log('GABLE checked all six roofs')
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
