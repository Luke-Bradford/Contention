"""Matched staging views. Controlled section inputs, with no changes to the battle level."""

from math import atan, degrees, hypot

import unreal as ue

from gun_light import daylight

from course_study import MESH, Rot, V, full_detail, load, scene
from spall import SLOTS, cells, origin, pack, plane
from spall_import import MEL, path, run

# Six-cell layout visible in the south view of #1228's holed house.
# The preceding single hit and farmhouse edge cases are constructed controls.
MARKS = {
    "village_house_1": [(5, 0, 2), (4, 0, 1), (6, 0, 1), (4, 1, 1), (5, 1, 1), (6, 1, 1)],
    "farmhouse": [(1, 1, 2), (2, 1, 1), (4, 3, 2), (5, 3, 2), (6, 4, 1), (7, 6, 2)],
}


def control():
    mat = ue.new_object(ue.Material)
    rgb = MEL.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -360, 0)
    rgb.set_editor_property("constant", ue.LinearColor(.015, .013, .012, 1.))
    if not MEL.connect_material_property(rgb, "", ue.MaterialProperty.MP_BASE_COLOR):
        raise ValueError("Control")
    MEL.recompile_material(mat)
    return mat


def record(root, folder, dest):
    run(root, folder, reopen=True)
    world, spawn, _, frame = scene(dest)

    def actor(asset):
        a = spawn(ue.StaticMeshActor)
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_static_mesh(full_detail(asset))
        c.set_forced_lod_model(1)
        a.set_actor_location(V(0, 0, -10), False, True)
        return a

    daylight(world)
    dark = control()
    for name, marks in MARKS.items():
        label = "House" if name == "village_house_1" else "Farm"
        house = actor(MESH + "SM_" + name)
        attic = actor(MESH + "SM_" + name + "_attic")
        attic.static_mesh_component.set_visibility(False)
        c = house.static_mesh_component
        slots = c.get_editor_property("static_mesh").get_editor_property("static_materials")
        by_name = {str(slot.get_editor_property("material_slot_name")): i for i, slot in enumerate(slots)}
        original = {key: c.get_material(by_name[key]) for key in SLOTS}
        x0, y0 = origin(name)
        boxes = []
        for i, j, side in marks:
            z, slope = plane(name, i, j)
            slab = actor("/Engine/BasicShapes/Cube")
            slab.static_mesh_component.set_material(0, dark)
            slab.static_mesh_component.set_cast_shadow(False)
            slab.set_actor_scale3d(V(side, side, .05))
            dz = 2.5 / hypot(1., slope)
            slab.set_actor_location_and_rotation(
                V((2 * i + 1 - x0) * 100, (y0 - 2 * j - 1) * 100 + slope * dz, z * 100 + dz - 10),
                Rot(roll=degrees(atan(slope))), False, True,
            )
            boxes.append(slab)

        def show(state):
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (150, 40):
                frame(label + state, h, -90)

        show("Boxes")
        for slab in boxes:
            slab.static_mesh_component.set_visibility(False)
        show("Intact")
        for key in SLOTS:
            c.set_material(by_name[key], load(path(name, key)))
        chips = attic.static_mesh_component
        chip_slots = chips.get_editor_property("static_mesh").get_editor_property("static_materials")
        clay, = [i for i, slot in enumerate(chip_slots) if str(slot.get_editor_property("material_slot_name")) == "ClayTile"]
        chips.set_material(clay, load(path(name, "ClayTile")))
        chips.set_visibility(True)
        for state, pieces in (
            ("Zero", []), ("First", [(*marks[0][:2], 1)]), ("Open", marks[:1]),
            ("Hit", marks), ("All", [(i, j, 2) for i, j in sorted(cells(name))]),
            ("Reload", marks), ("Clear", []),
        ):
            data = pack(name, pieces, 83)
            chips.set_custom_primitive_data_float_array(0, data)
            c.set_custom_primitive_data_float_array(0, data)
            show(state)
        for key in SLOTS:
            c.set_material(by_name[key], original[key])
        attic.static_mesh_component.set_visibility(False)
        show("Restored")
        # Keep the reverse views outside the pairs above. A different
        # capture count changes the renderer's temporal sampling phase.
        for key in SLOTS:
            c.set_material(by_name[key], load(path(name, key)))
        chips.set_visibility(True)
        for state, pieces in (("Hit", marks), ("All", [(i, j, 2) for i, j in sorted(cells(name))])):
            data = pack(name, pieces, 83)
            chips.set_custom_primitive_data_float_array(0, data)
            c.set_custom_primitive_data_float_array(0, data)
            frame(label + state, 40, 63)
        chips.set_visibility(False)
        c.set_visibility(False)
