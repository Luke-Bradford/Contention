"""Private UE 5.8 probe. Compare the reloaded LOD with its contact table, then time a fixed view."""

from collections import Counter
import math
from math import radians, tan
from pathlib import Path
from statistics import median
import struct
from time import perf_counter_ns

import unreal as ue

from ardent_import import DEST
from ardent_take import Take, batches as plate_batches
from brew import private_stage
from brew_import import asset
from eject_gpu import R, blank_stage
from muzzle_gpu import set_data, transform

V = ue.Vector
ROT = ue.Rotator


def triangles(points, indices):
    # Ignore render vertex splits, winding and index ordering.
    return Counter(tuple(sorted(points[j] for j in indices[i:i+3])) for i in range(0, len(indices), 3))


ORIGINAL = (DEST+'/SM_Ardent_Plate',)


def check(folder, raw_name="plate.raw", asset_path=ORIGINAL[0]):
    data = (folder/raw_name).read_bytes()
    n, count = struct.unpack_from('<II', data)
    points = list(struct.iter_unpack('<fff', data[8:8+12*n]))
    indices = struct.unpack_from(f'<{count}I', data, 8+12*n)
    mesh = asset(asset_path)
    raw, ids = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)[:2]
    # -90 degrees about +Z in the driving frame.
    # A decimal rounding boundary can split two representations of one vertex.
    # Snap to the source position only within 20 microns, before counting faces.
    unique = set(points)
    matched = []
    worst = 0.
    for p in raw:
        q = p.y, -p.x, p.z
        nearest = min(unique, key=lambda v: math.dist(q, v))
        worst = max(worst, math.dist(q, nearest))
        matched.append(nearest)
    if worst > .002:
        raise ValueError(f'Plate vertex shifted {worst} cm')
    actual = triangles(matched, list(ids))
    wanted = triangles(points, indices)
    if actual != wanted:
        raise ValueError(f'Plate shape changed {sum((wanted-actual).values())} {list(wanted-actual)[:1]} '
                         f'{list(actual-wanted)[:1]}')
    ue.log(f'SKIRT matched {sum(actual.values())} triangles, worst vertex error {worst} cm')


def run(root, kit, trace, *, plates=ORIGINAL, stations=(0,)*14):
    private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    plates, stations = plate_batches(plates, stations)
    if plates == ORIGINAL:
        check(Path(kit))
    take = Take(trace)
    world, actors = blank_stage()
    created = []

    def spawn(kind=ue.StaticMeshActor):
        a = actors.spawn_actor_from_class(kind, V(), ROT(), transient=True)
        created.append(a)
        return a

    def batch(mesh, fields=0):
        owner = spawn()
        sub = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        handle, why = sub.add_new_subobject(ue.AddNewSubobjectParams(
            parent_handle=sub.k2_gather_subobject_data_for_instance(owner)[0],
            new_class=ue.InstancedStaticMeshComponent))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        c = lib.get_associated_object(lib.get_data(handle))
        if not c:
            raise ValueError(str(why))
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        settings = mesh.get_editor_property('nanite_settings')
        if settings.get_editor_property('enabled'):
            settings.set_editor_property('enabled', False)
            mesh.set_editor_property('nanite_settings', settings)
        c.set_static_mesh(mesh)
        c.set_forced_lod_model(1)
        if fields:
            c.set_num_custom_data_floats(fields)
        return c

    try:
        light = spawn(ue.DirectionalLight)
        light.set_actor_rotation(ROT(pitch=-42., yaw=135.), False)
        lamp = light.get_component_by_class(ue.DirectionalLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_intensity(5.)
        floor = spawn()
        floor.static_mesh_component.set_static_mesh(asset('/Engine/BasicShapes/Cube'))
        floor.set_actor_scale3d(V(300., 300., .4))
        floor.set_actor_location(V(0., 0., -20.), False, True)
        hull, tower = [batch(asset('/Game/Units/Vehicles/SM_adc_mbt_'+n)) for n in ('Hull', 'Turret')]
        rail, rack = [batch(asset(DEST+'/SM_Ardent_'+n), 6) for n in ('Rail', 'Rack')]
        batches = [batch(asset(path), 6) for path in plates]
        for j in range(24):
            x, y = (j % 6 - 2.5) * 9., (j // 6 - 1.5) * 6.
            for c, dx, z, yaw in ((hull, 0., 0., 0.), (tower, .35, 1.87, 0.),
                                  (rail, 0., 0., -90.), (rack, .35, 1.87, -90.)):
                k = c.add_instance(transform(x+dx, y, z, (1., 1., 1.), radians(yaw)))
                if c in (rail, rack):
                    set_data(c, k, [.17, 0., 0., 0., 0., 0.])
            for i, row in enumerate(take.seats):
                side = -1 if i < 7 else 1
                pose = transform(x + row[17], y + side * 1.89, 1.24, (1., 1., 1.), radians(-90.*side))
                plate = batches[stations[i]]
                k = plate.add_instance(pose)
                set_data(plate, k, row[12:])
        camera = spawn(ue.SceneCapture2D)
        lens = camera.capture_component2d
        target = R.create_render_target2d(world, 1920, 1080, ue.TextureRenderTargetFormat.RTF_RGBA8)
        for key, value in dict(capture_every_frame=False, capture_on_movement=False, texture_target=target,
                               fov_angle=50., capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR).items():
            lens.set_editor_property(key, value)
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        for h in (40, 150, 150, 40):
            pitch = 42.17779 if h == 40 else 52.78174
            camera.set_actor_location_and_rotation(V(0, (100*h-150)/tan(radians(pitch)), 100*h),
                                                   ROT(yaw=-90., pitch=-pitch), False, True)
            pairs = []
            for rep in range(46):
                elapsed = {}
                for enabled in (rep % 2, 1-rep % 2):
                    for batch_part in (rail, rack, *batches):
                        batch_part.set_visibility(bool(enabled), False)
                    start = perf_counter_ns()
                    lens.capture_scene()
                    R.read_render_target_raw_pixel(world, target, 960, 540, False)
                    elapsed[enabled] = (perf_counter_ns()-start)*1.e-6
                if rep >= 10:
                    pairs.append((elapsed[0], elapsed[1], elapsed[1]-elapsed[0]))
            ue.log(f'SKIRT {h} m 24 tanks ms off, on, paired difference {list(map(median, zip(*pairs)))}')
    finally:
        for a in reversed(created):
            actors.destroy_actor(a)
