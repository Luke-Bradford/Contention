"""Compare the archived and revised wall materials. Private blank UE render stage only."""
from math import atan, degrees, isfinite, radians, tan

import unreal as ue

from eject_gpu import blank_stage
from hearth import panel, templates
from hearth_gpu import R, set_data
from lintel_probe import camera, contrast, indices, ratios, regions
from ruin_fire_import import BASE, FAMILIES, asset
from lintel_build import ROOT as NEW

W, H = 193, 159
OLD = '/Game/Bench/Court'
MODE = ue.SceneCaptureSource


def run(ruins, hearth):
    walls, openings = indices(ruins, hearth)
    pieces, start = walls['pieces'], openings['first']
    world, actors = blank_stage()
    created = []
    target = R.create_render_target2d(world, W, H, ue.TextureRenderTargetFormat.RTF_RGBA32F)

    def spawn(kind):
        a = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(a)
        return a

    def batch():
        parent = spawn(ue.StaticMeshActor)
        parent.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        sub = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        handle, why = sub.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=sub.k2_gather_subobject_data_for_instance(parent)[0],
            new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        part = lib.get_associated_object(lib.get_data(handle))
        if not part:
            raise RuntimeError(str(why))
        part.set_mobility(ue.ComponentMobility.MOVABLE)
        part.set_num_custom_data_floats(10)
        part.set_cast_shadow(False)
        return part

    def view(height, angle):
        eye, pitch, yaw = camera(height, angle)
        cam.set_actor_location_and_rotation(ue.Vector(*eye),
            ue.Rotator(pitch=-degrees(pitch), yaw=degrees(yaw)), False, True)

    def take(mode=MODE.SCS_BASE_COLOR):
        lens.set_editor_property('capture_source', mode)
        lens.capture_scene()
        data = R.read_render_target_raw(world, target, False)
        values = ([p.r for p in data] if mode==MODE.SCS_SCENE_DEPTH else
                  [.2126*p.r+.7152*p.g+.0722*p.b for p in data])
        if len(values)!=W*H or not isfinite(sum(values)):
            raise ValueError('Invalid readback')
        return values

    try:
        cam = spawn(ue.SceneCapture2D)
        lens = cam.capture_component2d
        for name, value in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                                fov_angle=degrees(2*atan(tan(radians(25))*W/1920))).items():
            lens.set_editor_property(name, value)
        wall = batch()
        for family in FAMILIES:
            key = f'r14_{family}_wall_4m_2f_crest_a'
            holes = pieces[key]['openings']
            mesh = asset(f'{BASE}/Pieces/{key}/{key}/StaticMeshes/SM_{key}')
            wall.clear_instances()
            wall.set_static_mesh(mesh)
            wall.add_instance(ue.Transform(), world_space=True)

            def material(name):
                return wall.create_dynamic_material_instance(0, asset(name))

            active, burnt = [], []
            for root, ash in ((OLD+'/Hearth', OLD+'/RuinFire'), (NEW, NEW)):
                m = material(root+'/M_Streak_'+family)
                m.set_scalar_parameter_value('FirstTile', start[key])
                m.set_scalar_parameter_value('WindowCount', len(holes))
                active.append(m)
                m = material(ash+'/M_BurntRuin_'+family)
                m.set_scalar_parameter_value('BurnTile', pieces[key]['tile'])
                burnt.append(m)
            ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
            for height in (40, 150):
                for angle in (0, -45, 45):
                    view(height, angle)
                    wall.set_material(0, mesh.get_material(0))
                    take()
                    clean = take()
                    zones = regions(height, angle, W, H, holes, take(MODE.SCS_SCENE_DEPTH))
                    records, gains = [], []
                    for hot, cold in zip(active, burnt):
                        wall.set_material(0, hot)
                        for age in (.16, .45, 1.):
                            set_data(wall, 0, [age, age]+[0.]*8)
                            records.append(ratios(clean, take(), zones))
                        wall.set_material(0, cold)
                        charred = take()
                        records.append(ratios(clean, charred, zones))
                        gains.append(max(charred[i]-clean[i] for zone in zones for i in zone))
                    contrast(records)
                    summary = ' '.join(','.join(f'{n:.3f}' for n in row) for row in records)
                    ue.log(f'LINTEL result {family} {height} {angle} {summary}')
                    ue.log(f'LINTEL gain {family} {height} {angle} {gains}')
                    if gains[1]>.01:
                        raise ValueError('Pale mark added to exterior base colour')
                view(height, 180)
                zones = regions(height, 180, W, H, holes, take(MODE.SCS_SCENE_DEPTH), interior=True)
                wall.set_material(0, burnt[0])
                previous = take()
                wall.set_material(0, burnt[1])
                revised = take()
                diffs = [abs(previous[i]-revised[i]) for zone in zones for i in zone]
                ue.log(f'LINTEL inside {family} {height} {len(diffs)} {max(diffs):.5f}')
                if len(diffs)<20 or max(diffs)>.005:
                    raise ValueError('Changed interior')
        # Isolate just the deposit against a lit procedural wall. Both
        # flame and reveal glow must remain off through the sweep.
        wall.clear_instances()
        cube = asset('/Engine/BasicShapes/Cube')
        backing = spawn(ue.StaticMeshActor)
        backing.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        backing.static_mesh_component.set_static_mesh(cube)
        backing.set_actor_scale3d(ue.Vector(8., .2, 5.))
        backing.set_actor_location(ue.Vector(200., -8.8, 200.), False, True)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-48., yaw=-90.), False)
        light = sun.get_component_by_class(ue.DirectionalLightComponent)
        light.set_mobility(ue.ComponentMobility.MOVABLE)
        light.set_intensity(8.)
        light.set_cast_shadows(False)
        pane = batch()
        pane.set_static_mesh(cube)
        centre, scale, shape = panel(1.2, 1.4, .5, 1.6)
        loc = ue.Vector(200., 100*centre[1], 90.+100*centre[2])
        pane.add_instance(ue.Transform(location=loc, scale=ue.Vector(*scale)), world_space=True)
        tile = next(templates({'first': start}, pieces))

        def lit(age, fire=0., phase=.2, heat=0.):
            set_data(pane, 0, [phase, fire, 0., age, heat, *shape, *tile])
            return take(MODE.SCS_SCENE_COLOR_HDR)

        for height in (40, 150):
            for angle in (0, 60):
                view(height, angle)
                marks = []
                for folder in (OLD+'/Hearth', NEW):
                    pane.set_material(0, asset(folder+'/M_HearthPane'))
                    lit(0.)
                    base = lit(0.)
                    amounts = [sum(b-c for b,c in zip(base, lit(age))) for age in (.16,.45,1.,0.)]
                    initial, growing, full, cleared = amounts
                    if not (0<initial<growing<full and abs(cleared)<.001):
                        raise ValueError(('Pane stages', height, angle, amounts))
                    marks.append(amounts)
                    burning = lit(1., 1., heat=1.)
                    flicker = lit(1., 1., phase=.5, heat=1.)
                    if sum(abs(b-c) for b,c in zip(burning, flicker))<.01:
                        raise ValueError('Frozen flame')
                ue.log(f'LINTEL pane {height} {angle} {marks}')
                if marks[1][1]<=marks[0][1]:
                    raise ValueError('Weak pane deposit')
    finally:
        try:
            if [a for a in reversed(created) if not actors.destroy_actor(a)]:
                raise RuntimeError('Actor cleanup failed')
        finally:
            R.release_render_target2d(target)
