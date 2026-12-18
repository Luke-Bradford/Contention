"""UE 5.8. Check the split LTV and window trace in a blank, private D3D12 stage."""
import json
from math import atan, degrees, isfinite, radians, sqrt, tan

import unreal as ue

from eject_gpu import R, blank_stage
from glass_import import asset, check

V = ue.Vector
ROT = ue.Rotator
KEYS = ('neg_front', 'neg_rear', 'pos_front', 'pos_rear')
PANELS = '/Game/Bench/Court/Combat/DoorTest/Run13/SM_'


def transform(point, axes, scale=(1., 1., 1.)):
    # Trace columns are the world X, Y, Z directions of the chip, in that order.
    a, b, c = axes
    t = a[0]+b[1]+c[2]
    if t > 0:
        w = sqrt(1+t)*.5
        q = ue.Quat((b[2]-c[1])/(4*w), (c[0]-a[2])/(4*w), (a[1]-b[0])/(4*w), w)
    else:
        i = max(range(3), key=lambda j: axes[j][j])
        j, k = (i+1)%3, (i+2)%3
        values = [0.]*3
        v = values[i] = sqrt(1+2*axes[i][i]-t)*.5
        values[j] = (axes[i][j]+axes[j][i])/(4*v)
        values[k] = (axes[i][k]+axes[k][i])/(4*v)
        q = ue.Quat(*values, (axes[j][k]-axes[k][j])/(4*v))
    result = ue.Transform(location=V(*point), scale=V(*scale))
    result.set_editor_property('rotation', q)
    return result


def load(trace):
    rows = []
    for line in trace.read_text(encoding='utf8').splitlines():
        a = list(map(float, line.split()))
        i = len(rows)
        if len(a) != 18 or not all(map(isfinite, a)) or a[:3] != [i//224, i//32%7, i%32]:
            raise ValueError('Unordered samples')
        rows.append(transform(a[3:6], (a[6:9], a[9:12], a[12:15]), a[15:]))
    if len(rows) != 8*7*32:
        raise ValueError('Missing poses')
    return rows


def run(folder, trace):
    world, actors = blank_stage()
    chip = check()
    rows = load(trace)
    mounts = json.loads((folder/'doors.json').read_bytes())['mounts']
    width, height = 356, 264
    made = []
    target = R.create_render_target2d(world, width, height)

    def spawn(kind=ue.StaticMeshActor):
        actor = actors.spawn_actor_from_class(kind, V(), ROT(), transient=True)
        made.append(actor)
        if kind == ue.StaticMeshActor:
            actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return actor

    def batch():
        owner = spawn()
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=parent, new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        inst = lib.get_associated_object(lib.get_data(handle))
        if not inst:
            raise RuntimeError(str(why))
        inst.set_mobility(ue.ComponentMobility.MOVABLE)
        inst.set_static_mesh(chip)
        inst.set_cast_shadow(False)
        return inst

    def read():
        lens.capture_scene()
        frame = R.read_render_target_raw(world, target, False)
        if len(frame) != width*height:
            raise RuntimeError('Incomplete read')
        return [p.r+p.g+p.b for p in frame]

    def changed(a, b):
        return sum(abs(x-y) > .02 for x, y in zip(a, b))

    results = []
    try:
        chips = batch()
        camera = spawn(ue.SceneCapture2D)
        lens = camera.capture_component2d
        for key, val in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                             fov_angle=degrees(2*atan(tan(radians(25))*width/1920)),
                             capture_source=ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR).items():
            lens.set_editor_property(key, val)
        for yaw, power in ((142., 4.), (-128., 1.5)):
            sun = spawn(ue.DirectionalLight)
            sun.set_actor_rotation(ROT(pitch=-48., yaw=yaw), False)
            lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
            lamp.set_mobility(ue.ComponentMobility.MOVABLE)
            lamp.set_cast_shadows(False)
            lamp.set_intensity(power)
        ground = spawn()
        ground.static_mesh_component.set_static_mesh(asset('/Engine/BasicShapes/Cube'))
        ground.static_mesh_component.set_material(0, asset('/Game/Environment/Vale/M_ValeGround'))
        ground.set_actor_scale3d(V(150., 150., .5))
        ground.set_actor_location(V(0., 0., -25.), False, True)
        carrier, turret = spawn(), spawn()
        panels = [spawn() for _ in KEYS]
        for team in ('adc_ltv', 'edp_ltv'):
            for row in range(8):
                pose = 'intact' if row<4 else 'damaged'
                state = team+'_'+pose
                mount = mounts[state]
                axes = list(zip(*mount['rotation']))
                carrier.static_mesh_component.set_static_mesh(asset(PANELS+state+'_carrier'))
                suffix = '_Damaged' if row>=4 else ''
                turret.static_mesh_component.set_static_mesh(asset('/Game/Units/Vehicles/SM_'+team+'_Turret'+suffix))
                turret.set_actor_location(V(*mount['turret_cm']), False, True)
                for door, key in zip(panels, KEYS):
                    door.static_mesh_component.set_static_mesh(asset(PANELS+team+'_'+key+'_whole'))
                    door.set_actor_transform(transform(mount['pins_cm'][key], axes), False, True)
                panel = panels[row%4].static_mesh_component
                whole = panel.get_editor_property('static_mesh')
                broken = asset(PANELS+team+'_'+KEYS[row%4]+'_broken')
                ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
                for h, pitch in ((40, 42.17779), (150, 52.78174)):
                    sign = 1 if row%4<2 else -1
                    d = (h*100-120)/tan(radians(pitch))
                    camera.set_actor_location_and_rotation(V(-70., sign*(d+155), 100*h),
                                                           ROT(pitch=-pitch, yaw=-90*sign), False, True)
                    chips.clear_instances()
                    panel.set_static_mesh(whole)
                    read()
                    before = read()
                    panel.set_static_mesh(broken)
                    after = read()
                    counts = [changed(before, after)]
                    for frame in range(7):
                        start = (row*7+frame)*32
                        chips.clear_instances()
                        chips.add_instances(rows[start:start+32], False, True)
                        counts.append(changed(after, read()))
                    chips.clear_instances()
                    counts.append(changed(after, read()))
                    if min(counts[:-1]) <= 0 or counts[-1] != 0:
                        raise ValueError(f'Glass check failed {state} {KEYS[row%4]} {h} m {counts}')
                    results.append((state, KEYS[row%4], h, counts))
        return results
    finally:
        try:
            if [a for a in reversed(made) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
