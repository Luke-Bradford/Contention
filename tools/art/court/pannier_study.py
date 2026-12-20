"""Unreal 5.8. Compare in the same west-lane passage, including an isolated paint control."""

import json
import os
from pathlib import Path

import unreal as ue
from course_study import full_detail
from muzzle_gpu import set_data
import furrow_study
import ardent_import
import pannier_skin
import keel_skin
from pannier_import import DEST
from reed_study import Study
from vale_map_digest import map_digests


def enamel():
    lib = ue.MaterialEditingLibrary
    base = ue.MaterialProperty.MP_BASE_COLOR
    mat = ue.load_asset("/Game/Units/Vehicles/Run13/M_Vehicle_adc")
    layer = lib.get_material_property_input_node(mat, base)
    old = layer.get_editor_property("code")
    if old.count(keel_skin.DRIVING) != 1 or old.count(keel_skin.TURRET[0]) != 1:
        raise ValueError("Wrong hull shader")
    layer.set_editor_property("code", old.replace(keel_skin.DRIVING, pannier_skin.DRIVING)
                              .replace(keel_skin.TURRET[0], pannier_skin.TURRET[0]))
    lib.recompile_material(mat)
    mat = ue.load_asset(ardent_import.DEST + "/M_Ardent_Plate")
    mask = lib.get_material_property_input_node(mat, base)
    (layer,) = lib.get_inputs_for_material_expression(mat, mask)
    layer.set_editor_property("code", pannier_skin.FITTINGS)
    lib.recompile_material(mat)


class Passage(Study):
    def attach(self, component, make_batch):
        def remember(mesh):
            group = make_batch(mesh)
            if mesh.get_name() == "SM_Ardent_Rail":
                self.rail = group
            if mesh.get_name() == "SM_Ardent_Rack":
                self.rack = group
            return group

        super().attach(component, remember)

    def render(self, world, frame, armour, z):
        parts = {}

        def retain(name, *args):
            parts[name] = armour(name, *args)
            return parts[name]

        def baseline(name, h, yaw):
            if name == "After":
                frame("Before", h, yaw)

        def pair(name):
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (150, 40):
                frame(name, h, -90)

        super().render(world, baseline, retain, z)
        # The old drive defaults to -2 (bypass). -1 enables the dry finish without
        # enabling the impact mark in brew_finish.CHIP.
        parts["Hull"].get_material(0).set_scalar_parameter_value("Ignition", -1.0)
        pair("Paint")

        if self.rack.get_instance_count() != 1 or self.rail.get_instance_count() != 1:
            raise ValueError("Expected a single turret")
        seat = self.rack.get_instance_transform(0, world_space=True)
        base = self.rail.get_instance_transform(0, world_space=True)
        self.rack.clear_instances()
        self.rail.clear_instances()

        def mount(kind, pose, seed):
            group = self.make_batch(full_detail(DEST + "/SM_Pannier_" + kind))
            group.set_num_custom_data_floats(6)
            group.set_forced_lod_model(1)
            i = group.add_instance(pose, world_space=True)
            set_data(group, i, (seed, 0, 0, 0, 0, 0))
            return group, i

        enamel()
        mount("Carrier", base, 0.17)
        mount("Cage", seat, 0.35)
        load, i = mount("Load", seat, 0.35)
        pair("Fitted")
        # The render target alternates between two sample patterns every pair.
        # Retain a control pair, then compare the hit at the matching phase.
        pair("Repeat")
        set_data(load, i, self.mark)
        pair("Hit")
        # Do not perturb the matched series with the diagnostic camera cut.
        frame("Reverse", 40, 90)


def record(root, dest):
    organic = root.parent / "Organic"
    plan = Path(os.environ["CONTENTION_REPO"]) / "data/maps/brodek_vale/map.json"
    field = root / "Shoulder"
    if json.loads((field / "reed_field.json").read_bytes())["map_sha256"] not in map_digests(plan.read_bytes()):
        raise ValueError("Wrong field layout")
    travel = Passage(root / "Drive", field, organic)
    travel.mark = json.loads((root / "contact.json").read_bytes())
    furrow_study.record(root, organic, dest, travel=travel)
