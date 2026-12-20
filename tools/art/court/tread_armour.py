"""Intact fittings and Keel weathering for the private Vale movement study."""

import unreal as ue
import brew_finish
import keel_skin
from ardent_import import DEST
from course_study import full_detail
from muzzle_gpu import set_data
from spur_import import DEST as SPUR
from spur_sheet import BANK, NAMES


def dress(component, hull, turret):
    # Only in the disposable editor session. Reuse the Tank film finish on
    # the existing shared driving material and three installed fitting materials.
    lib = ue.MaterialEditingLibrary
    for part in ("Plate", "Rail", "Rack"):
        mat = ue.load_asset(DEST + "/M_Ardent_" + part)
        mask = lib.get_material_property_input_node(mat, ue.MaterialProperty.MP_BASE_COLOR)
        (layer,) = lib.get_inputs_for_material_expression(mat, mask)
        if not isinstance(layer, ue.MaterialExpressionCustom):
            raise ValueError("Missing fitting material")
        layer.set_editor_property("code", keel_skin.FITTINGS)
        lib.recompile_material(mat)
    owner = hull.get_owner()
    origin = owner.get_actor_location()
    brew_finish.finish(owner, origin, origin, False, under_plate=True, weather=keel_skin)
    top = turret.create_dynamic_material_instance(0, turret.get_material(0))
    top.set_scalar_parameter_value("OnTurret", 1.0)

    def group(path):
        batch = component(full_detail(path))
        batch.set_num_custom_data_floats(6)
        batch.set_forced_lod_model(1)
        return batch

    def mount(batch, actor, point, angle, seed, along=0.0):
        loc = actor.get_actor_transform().transform_location(ue.Vector(*point))
        orientation = ue.Rotator(yaw=angle).combine(actor.get_actor_rotation())
        pose = ue.Transform(location=loc)
        pose.set_editor_property("rotation", orientation.quaternion())
        index = batch.add_instance(pose)
        set_data(batch, index, (seed, 0.0, 0.0, 0.0, 0.0, along))

    mount(group(DEST + "/SM_Ardent_Rail"), owner, (0, 0, 0), -90, 0.17)
    mount(group(DEST + "/SM_Ardent_Rack"), turret.get_owner(), (0, 0, 0), -90, 0.35)
    plates = [group(SPUR + "/SM_Spur_" + name) for name in NAMES]
    # ardent_sides.h mount and Mark::pack, then the kit's -90 degree render yaw.
    for i, bank in enumerate(BANK):
        side = -1 if i < 7 else 1
        u = -300 + 97 * (i % 7)
        mount(plates[bank], owner, (u, side * 189, 124), -90 * side, ((i * 37 + 11) % 97) / 97, u * 0.01)
