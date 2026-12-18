"""In-memory D3D12 checks on a private blank stage with the Wreck13 family."""
import json
from math import atan, cos, degrees, hypot, radians, sin, tan
from statistics import median

import unreal as ue

from eject_gpu import blank_stage
from hull_fire import HEIGHT, NAME, SLOTS, cue
import hull_import
from muzzle_gpu import R, set_data, transform
from wreck_char import FOLDER13
from wreck_records import PAIRS, UNITS


def run(folder):
    world, actors = blank_stage()
    hull_import.run(folder, verify=True)
    light = json.loads((folder/'hull_light.json').read_bytes())
    cube = hull_import.asset('/Engine/BasicShapes/Cube')
    width, height = 232, 226
    created = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind=ue.StaticMeshActor):
        actor = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(actor)
        if kind == ue.StaticMeshActor:
            actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return actor

    def setup():
        owner = spawn()
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        fire = lib.get_associated_object(lib.get_data(handle))
        if not fire:
            raise RuntimeError(str(why))
        fire.set_mobility(ue.ComponentMobility.MOVABLE)
        fire.set_static_mesh(cube)
        fire.set_num_custom_data_floats(len(SLOTS[NAME]))
        fire.set_cast_shadow(False)
        fire.set_material(0, hull_import.asset(hull_import.ROOT+'/M_'+NAME))
        return fire

    def look(h, angle, aim):
        pitch = 42.17779 if h == 40 else 52.78174
        d = (h*100-aim.z)/tan(radians(pitch))
        eye = ue.Vector(aim.x-d*cos(radians(angle)), aim.y-d*sin(radians(angle)), h*100)
        camera.set_actor_location_and_rotation(eye, ue.Rotator(pitch=-pitch, yaw=angle), False, True)

    def draw(heat, oil, wind=(.14, .04), bottom=0., top=HEIGHT):
        centre, scale, controls, _, _ = cue(
            socket_m, 0., .24, heat, wind, 1., light, oil=oil, bottom=bottom, top=top, sky=1., sun=(.6, .5))
        fire.clear_instances()
        i = fire.add_instance(transform(*centre, scale), world_space=True)
        set_data(fire, i, controls)
        return read()

    def read():
        capture.capture_scene()
        pixels = R.read_render_target_raw(world, target, False)
        if len(pixels) != width*height:
            raise ValueError('Missing scene samples')
        return [(p.r, p.g, p.b) for p in pixels]

    try:
        camera = spawn(ue.SceneCapture2D)
        capture = camera.capture_component2d
        for key, value in dict(capture_every_frame=False, capture_on_movement=False,
                               fov_angle=degrees(2*atan(tan(radians(25))*width/1920)), texture_target=target,
                               capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR).items():
            capture.set_editor_property(key, value)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=142.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        lamp.set_cast_shadows(False)
        ground = spawn()
        ground.static_mesh_component.set_static_mesh(cube)
        ground.set_actor_scale3d(ue.Vector(150., 150., .5))
        ground.set_actor_location(ue.Vector(0., 0., -25.), False, True)
        ground.static_mesh_component.set_material(0, hull_import.asset('/Game/Environment/Vale/M_ValeGround'))
        wall = spawn()
        wall.static_mesh_component.set_static_mesh(cube)
        wall.set_actor_scale3d(ue.Vector(.5, 40., 40.))
        wall.set_actor_hidden_in_game(True)
        fire = setup()
        body, head = spawn(), spawn()
        counts = {40: [], 150: []}
        for unit in UNITS:
            for lower, upper in PAIRS.values():
                prefix = FOLDER13+'/SM_'+unit+'_'
                mesh = body.static_mesh_component
                mesh.set_static_mesh(hull_import.asset(prefix+lower))
                head.set_actor_hidden_in_game(lower == 'turret_off')
                if lower != 'turret_off':
                    head.static_mesh_component.set_static_mesh(hull_import.asset(prefix+upper))
                    head.set_actor_location_and_rotation(
                        mesh.get_socket_location('Turret'), ue.Rotator(yaw=29.), False, True)
                if not mesh.does_socket_exist('Fire'):
                    raise ValueError(prefix+lower+' has no Fire socket')
                socket = mesh.get_socket_location('Fire')
                socket_m = (socket.x*.01, socket.y*.01, socket.z*.01)
                ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
                for h in counts:
                    for angle in (45., 225.):
                        look(h, angle, socket)
                        # New views can page in finer opaque geometry. Bracket
                        # each trial with two reads without the effect instance.
                        for _ in range(4):
                            fire.clear_instances()
                            off = read()
                            on = draw(1., 1.)
                            cold = draw(0., 0.)
                            fire.clear_instances()
                            if read() == off:
                                break
                        else:
                            raise ValueError(f'Unstable background {unit} {lower} {angle} at {h} m')
                        hot = [i for i, (a, b) in enumerate(zip(off, on))
                               if b[0]-a[0] > .08 and b[0]-a[0] > 1.35*(b[2]-a[2])]
                        if not hot or min(hypot(i%width+.5-width/2, i//width+.5-height/2) for i in hot) > 3.:
                            raise ValueError(f'Detached flame on {unit} {lower} {angle} at {h} m')
                        if cold != off:
                            # Toggling the entire translucent pass changes ground
                            # samples at the crop edge, even before first ignition.
                            for i, (a, b) in enumerate(zip(off, cold)):
                                x, y = i % width, i // width
                                border = min(x, y, width-1-x, height-1-y)
                                if a != b and (border >= 8 or max(abs(p-q) for p, q in zip(a, b)) > 1/255):
                                    raise ValueError(f'Residual fire {unit} {lower} {angle} at {h} m {x} {y}')
                        counts[h].append(len(hot))
        for h, samples in counts.items():
            ue.log(f'HULL {h} m {len(samples)} views, hot pixels {min(samples)} {median(samples)} {max(samples)}')
            look(h, 0., socket)
            wall.set_actor_location(socket+ue.Vector(-750., 0., 950.), False, True)
            exposed = draw(1., 1.)
            wall.set_actor_hidden_in_game(False)
            if draw(1., 1.) != draw(0., 0.):
                raise ValueError('Leaking through cover')
            wall.set_actor_hidden_in_game(True)
            if exposed != draw(1., 1.):
                raise ValueError('Failed to recover after occlusion')
            look(h, 0., socket+ue.Vector(0., 0., 540.))
            base = draw(0., 0.)
            for sign in (-1, 1):
                wind = (0., sign*.5)
                smoke = draw(0., 1., wind, bottom=1.6)
                weights = [abs(p[0]-q[0]) for p, q in zip(base, smoke)]
                shift = sum((i%width+.5-width/2)*w for i, w in enumerate(weights))/max(.001, sum(weights))
                if sign*shift < 5. or draw(0., 1., wind, bottom=HEIGHT) != base:
                    raise ValueError('Smoke drift or expiry failed')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
