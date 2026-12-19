"""A/B the two wreck materials in an empty physical project. Not a battle GPU budget."""

import json
from math import radians, tan
from statistics import median
from time import perf_counter_ns

import unreal as ue

import brew
import brew_import
import coal_import
from eject_gpu import blank_stage
from hull_fire import HEIGHT, cue
import hull_import
from muzzle_gpu import R, set_data, transform
from brew_study import FOLDER13


def run(root):
    coal_import.build(root, verify=True)
    pulses = json.loads((root.parent / "Hull907/hull_light.json").read_bytes())
    world, actors = blank_stage()
    target = R.create_render_target2d(world, 1920, 1080, ue.TextureRenderTargetFormat.RTF_RGBA8)
    created = []

    def spawn(kind=ue.StaticMeshActor):
        actor = actors.spawn_actor_from_class(kind, ue.Vector(), ue.Rotator(), transient=True)
        created.append(actor)
        return actor

    def batch(n):
        owner = spawn()
        sub = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        handle, why = sub.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=sub.k2_gather_subobject_data_for_instance(owner)[0],
            new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        group = lib.get_associated_object(lib.get_data(handle))
        if not group:
            raise RuntimeError(str(why))
        group.set_mobility(ue.ComponentMobility.MOVABLE)
        group.set_static_mesh(brew_import.asset("/Engine/BasicShapes/Cube"))
        group.set_cast_shadow(False)
        group.set_num_custom_data_floats(n)
        return group

    try:
        camera = spawn(ue.SceneCapture2D)
        capture = camera.capture_component2d
        for k, v in dict(capture_every_frame=False, capture_on_movement=False,
                         always_persist_rendering_state=True, texture_target=target,
                         fov_angle=50., capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR).items():
            capture.set_editor_property(k, v)
        sun = spawn(ue.DirectionalLight)
        sun.set_actor_rotation(ue.Rotator(pitch=-42., yaw=174.), False)
        lamp = sun.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(2.)
        floor = spawn()
        floor.static_mesh_component.set_static_mesh(brew_import.asset('/Engine/BasicShapes/Cube'))
        floor.set_actor_scale3d(ue.Vector(350., 350., .4))
        floor.set_actor_location(ue.Vector(0., 0., -20.), False, True)
        groups = [(batch(11), "HullFire", hull_import.ROOT, 4.2),
                  (batch(14), "Brew", brew_import.ROOT, .35)]
        bodies = []
        for j in range(5):
            body = spawn()
            part = body.static_mesh_component
            part.set_mobility(ue.ComponentMobility.MOVABLE)
            part.set_static_mesh(brew_import.asset(FOLDER13+'/SM_adc_mbt_turret_off'))
            body.set_actor_location_and_rotation(ue.Vector((j-2)*915., 0., 0.), ue.Rotator(yaw=74.), False, True)
            v = part.get_socket_location("Fire")
            bodies.append((v.x*.01, v.y*.01, v.z*.01))
        for group, name, folder, t in groups:
            pair = [brew_import.asset(k+'/M_'+name) for k in (folder, coal_import.ROOT)]
            for j, origin in enumerate(bodies):
                p = .03+.19*j
                centre, scale, data, _, _ = cue(origin, t, p, 1., (1.5, .3), 5.2, pulses, oil=1.,
                                                bottom=0., top=min(HEIGHT, t*5.2), sky=1., sun=(-.71, -.55))
                i = group.add_instance(transform(*centre, scale), world_space=True)
                set_data(group, i, brew.instance(data, t, p, brewed=True) if name == brew.NAME else data)
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (40, 150, 150, 40):
                pitch = 42.17779 if h == 40 else 52.78174
                eye = ue.Vector(0., (h*100-235.)/tan(radians(pitch)), h*100.)
                camera.set_actor_location_and_rotation(eye, ue.Rotator(yaw=-90., pitch=-pitch), False, True)
                pairs = []
                for rep in range(52):
                    elapsed = {}
                    for index in (rep % 2, 1 - rep % 2):
                        group.set_material(0, pair[index])
                        start = perf_counter_ns()
                        capture.capture_scene()
                        R.read_render_target_raw_pixel(world, target, 960, 540, False)
                        elapsed[index] = (perf_counter_ns()-start)*1.e-6
                    if rep >= 12:
                        pairs.append((elapsed[0], elapsed[1], elapsed[1]-elapsed[0]))
                ue.log(f"COAL {name} {h} ms prior, new, paired delta {list(map(median, zip(*pairs)))}")
            group.clear_instances()
    finally:
        for actor in reversed(created):
            actors.destroy_actor(actor)
        R.release_render_target2d(target)
