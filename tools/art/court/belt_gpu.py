"""Private UE D3D12 comparison with the installed #1031 guns, Vale ground and grass."""
from math import atan, cos, degrees, radians, sin, tan

import unreal as ue

from belt import FAR, NEAR, dark_sample, measure, require_contrast
from belt_import import ROOT, SIDES, asset, gun, original, run as check_materials

R = ue.RenderingLibrary
SUN_INTENSITY = 8.
CLUMPS = ((-31, -36), (27, -24), (25, 6), (8, -47), (-29, 18), (51, 34), (-12, -9))


def run(low_sun=False):
    width, height = 64, 56
    elevation, bearings, views = ((23., (97., 291.), range(13, 373, 15)) if low_sun
                                  else (40., (45., 215.), range(0, 360, 45)))
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Run on a private blank level')
    check_materials(verify=True)
    ground = asset('/Game/Environment/Vale/M_ValeGround')
    plane = asset('/Engine/BasicShapes/Plane')
    tuft_material = asset('/Game/Environment/Dressing/M_Cover_grass')
    tufts = [asset(f'/Game/Environment/Dressing/Meshes/SM_grass_{i}') for i in range(3)]
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    created = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        if not a:
            raise RuntimeError(f'Failed to spawn {kind}')
        created.append(a)
        return a

    def mesh(model, material=None):
        a = spawn(ue.StaticMeshActor)
        b = a.static_mesh_component
        b.set_mobility(ue.ComponentMobility.MOVABLE)
        b.set_static_mesh(model)
        b.set_cast_shadow(False)
        if material:
            b.set_material(0, material)
        return a

    try:
        camera = spawn(ue.SceneCapture2D)
        c = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target,
                             capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR).items():
            c.set_editor_property(key, val)
        floor = mesh(plane, ground)
        floor.set_actor_scale3d(ue.Vector(18., 18., 1.))
        grass = [mesh(tufts[i % len(tufts)], tuft_material) for i in range(len(CLUMPS))]
        prop = mesh(gun('adc'))
        body = prop.static_mesh_component
        sun = spawn(ue.DirectionalLight)
        light = sun.get_component_by_class(ue.DirectionalLightComponent)
        light.set_mobility(ue.ComponentMobility.MOVABLE)
        light.set_intensity(SUN_INTENSITY)
        light.set_cast_shadows(False)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')

        def take():
            c.capture_scene()
            pixels = R.read_render_target_raw(world, target, False)
            if len(pixels) != width*height:
                raise ValueError('Incomplete readback')
            return [.2126*p.r + .7152*p.g + .0722*p.b for p in pixels]

        def view(x, y, h, yaw):
            pitch = 42.17779 if h == NEAR else 52.78174
            d = (h*100.-20.)/tan(radians(pitch))
            camera.set_actor_location_and_rotation(
                ue.Vector(x-d*cos(radians(yaw)), y-d*sin(radians(yaw)), 100*h),
                ue.Rotator(pitch=-pitch, yaw=yaw), False, True)

        last_bright = []

        def compare(stock, worn, dark=False):
            def sample():
                if not dark:
                    return take()
                pixels, last = dark_sample(take)
                last_bright.append(last)
                return pixels

            prop.set_actor_hidden_in_game(True)
            empty = sample()
            prop.set_actor_hidden_in_game(False)
            body.set_material(0, stock)
            old = sample()
            body.set_material(0, worn)
            new = sample()
            return measure(width, empty, old, new)

        results = []
        for side in SIDES:
            body.set_static_mesh(gun(side))
            stock, worn = original(side), asset(ROOT+'/MI_Belt_'+side)
            for x, y in ((17200., -46500.), (62200., -38900.)):
                prop.set_actor_location(ue.Vector(x, y, 0.), False, True)
                floor.set_actor_location(ue.Vector(x, y, 0.), False, True)
                for i, (dx, dy) in enumerate(CLUMPS):
                    grass[i].set_actor_location_and_rotation(ue.Vector(x+dx, y+dy, 0.),
                                                             ue.Rotator(yaw=i*137.), False, True)
                for yaw in bearings:
                    sun.set_actor_rotation(ue.Rotator(pitch=-elevation, yaw=yaw), False)
                    for h in (NEAR, FAR):
                        body.set_forced_lod_model(3)
                        view(x, y, h, 0.)
                        compare(stock, worn)  # warm the scene
                        for angle in views:
                            view(x, y, h, angle)
                            results.append((side, h, *compare(stock, worn)))
                # At each site check all three LODs under the second light bearing.
                sun.set_actor_rotation(ue.Rotator(pitch=-elevation, yaw=bearings[-1]), False)
                view(x, y, NEAR, 32.)
                for force in (1, 2, 3):
                    body.set_forced_lod_model(force)
                    stats = require_contrast([compare(stock, worn)], NEAR)
                    ue.log(f'BELT {side} {x},{y} LOD{force-1} {stats}')
                light.set_intensity(0.)
                seen, changed, _, _ = compare(stock, worn, dark=True)
                if seen or changed:
                    raise ValueError('Gun still visible with the light off')
                light.set_intensity(SUN_INTENSITY)
        for h in (NEAR, FAR):
            for side in SIDES:
                subset = [q[2:] for q in results if q[:2] == (side, h)]
                stats = require_contrast(subset, h)
                ue.log(f'BELT {side} {h}m sun {elevation} seen {min(q[0] for q in subset)}..{max(q[0] for q in subset)} '
                       f'changed {min(q[1] for q in subset)}..{max(q[1] for q in subset)} '
                       f'contrast (min, median, wins, zero baselines) {stats}')
        ue.log(f'BELT checked both cameras, {len(last_bright)} dark controls, latest bright read {max(last_bright)}')
        return results
    finally:
        try:
            failures = [a for a in reversed(created) if not actors.destroy_actor(a)]
            if failures:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
