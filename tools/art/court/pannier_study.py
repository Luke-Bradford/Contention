"""Unreal 5.8. Compare in the same west-lane passage, including an isolated paint control."""

import json

import unreal as ue
from course_study import full_detail
from muzzle_gpu import set_data
import furrow_study
from pannier_import import DEST
from reed_study import Study


class Passage(Study):
    def attach(self, component, make_batch):
        def remember(mesh):
            group = make_batch(mesh)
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

        if self.rack.get_instance_count() != 1:
            raise ValueError("Expected a single turret")
        seat = self.rack.get_instance_transform(0, world_space=True)
        self.rack.clear_instances()

        def mount(kind):
            group = self.make_batch(full_detail(DEST + "/SM_Pannier_" + kind))
            group.set_num_custom_data_floats(6)
            group.set_forced_lod_model(1)
            i = group.add_instance(seat, world_space=True)
            set_data(group, i, (0.35, 0, 0, 0, 0, 0))
            return group, i

        mount("Cage")
        load, i = mount("Load")
        pair("Fitted")
        set_data(load, i, self.mark)
        pair("Hit")


def record(root, dest):
    organic = root.parent / "Organic"
    travel = Passage(root / "Drive", root / "Shoulder", organic)
    travel.mark = json.loads((root / "contact.json").read_bytes())
    furrow_study.record(root, organic, dest, travel=travel)
