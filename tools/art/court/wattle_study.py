"""Controlled 64 m hedge comparison with the Ardent tank. Private stage only."""

import unreal as ue

import brew
from course_study import V, Rot, full_detail, height, lane, scene
from muzzle_gpu import transform
from wattle_row import row


def record(root, dest, *, candidate):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    world, spawn, component, frame = scene(dest, hedge=True)

    def armour(name, position, yaw):
        actor = spawn(ue.StaticMeshActor)
        mesh = actor.static_mesh_component
        mesh.set_mobility(ue.ComponentMobility.MOVABLE)
        mesh.set_static_mesh(full_detail("/Game/Units/Vehicles/SM_adc_mbt_" + name))
        mesh.set_forced_lod_model(1)
        actor.set_actor_location_and_rotation(position, Rot(yaw=yaw), False, True)
        return mesh

    x = -3.8
    y = lane(x)
    hull = armour("Hull", V(100 * x, 100 * y, 100 * height(x, y) - 5), 11.0)
    if not hull.does_socket_exist("Turret"):
        raise ValueError("Missing turret seat")
    armour("Turret", hull.get_socket_location("Turret"), -14.0)
    patches = {}

    def plant(key, at):
        if key not in patches:
            asset = full_detail("/Game/Environment/Dressing/Meshes/SM_" + key)
            slots = asset.get_editor_property("static_materials")
            if candidate and (len(slots) != 1 or asset.get_material(0).get_name() != "M_ValeThorn"):
                raise ValueError("Unknown hedge material")
            ue.log(f"ROW {key} {asset.get_num_triangles(0)} triangles {len(slots)} slots")
            patches[key] = component(asset)
        patches[key].add_instance(at)

    for state in ("Standing", "Cut") if candidate else ("Original",):
        for patch in patches.values():
            patch.clear_instances()
        for key, x, y, depth, scale, yaw in row(state):
            plant(key, transform(x, y, height(x, y) - depth, scale, yaw))
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        for h in (40, 150):
            frame(state, h, -65, offset_y=9.6)
