"""Same planted ground, rigged intact hull. Stock and fitted share each final pose in XY."""

from hashlib import sha256
import json
from math import degrees
from pathlib import Path

import unreal as ue
import brew
import ride_material
import till_study
from spur_sheet import BANK, NAMES


class Study(till_study.Study):
    def attach(self, component, make_batch):
        self.gear = {}

        def remember(mesh):
            group = make_batch(mesh)
            name = mesh.get_name()
            if name.startswith(("SM_Spur_", "SM_Pannier_")):
                self.gear[name] = group
            return group

        super().attach(component, remember)

    def place(self, tick):
        row = tick - 100
        x, y, yaw = self.route[row]
        height, pitch, roll = self.seats[row]
        actor = self.parts["Hull"].get_owner()
        turret = self.parts["Turret"].get_owner()
        orient = ue.Rotator(yaw=-degrees(yaw), pitch=degrees(pitch), roll=degrees(roll))
        actor.set_actor_location_and_rotation(ue.Vector(100 * x, -100 * y, 100 * height), orient, False, True)
        ring = actor.get_actor_transform().transform_location(self.ring)
        turret.set_actor_location_and_rotation(
            ring, ue.Rotator(yaw=degrees(yaw) - 36.0).combine(orient), False, True
        )
        self.mid.set_scalar_parameter_value("RideFrame", float(row))

        def mount(name, i, owner, pivot=(0.0, 0.0, 0.0), angle=-90.0):
            loc = owner.get_actor_transform().transform_location(ue.Vector(*pivot))
            pose = ue.Transform(location=loc)
            pose.set_editor_property(
                "rotation", ue.Rotator(yaw=angle).combine(owner.get_actor_rotation()).quaternion()
            )
            if not self.gear[name].update_instance_transform(i, pose, True, True, True):
                raise RuntimeError("Missing attachment " + name)

        mount("SM_Pannier_Carrier", 0, actor)
        mount("SM_Pannier_Cage", 0, turret)
        mount("SM_Pannier_Load", 0, turret)
        for i, bank in enumerate(BANK):
            side = -1 if i < 7 else 1
            mount(
                "SM_Spur_" + NAMES[bank],
                BANK[:i].count(bank),
                actor,
                (-300 + 97 * (i % 7), side * 189, 124),
                -90 * side,
            )

    def render(self, world, frame, armour, z):
        self.parts = {}

        def retain(name, *args):
            self.parts[name] = armour(name, *args)
            return self.parts[name]

        def compare(label, h, yaw):
            if label == "Worked":
                frame("Stock", h, yaw)
                if h != 40:
                    return

                def pair(name):
                    for prefix in ("Control", ""):
                        for altitude in (150, 40):
                            frame(prefix + name, altitude, yaw)

                def cover(on):
                    for kind in NAMES:
                        self.gear["SM_Spur_" + kind].set_visibility(on, False)

                cover(False)
                pair("StockOpen")
                body = self.parts["Hull"]
                self.mid = body.get_material(0)
                self.ring = (
                    body.get_editor_property("static_mesh")
                    .find_socket("Turret")
                    .get_editor_property("relative_location")
                )
                mesh, texture, self.seats = self.installed
                ride_material.connect(texture)
                ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
                body.set_static_mesh(mesh)
                body.set_material(0, self.mid)
                self.place(600)
                pair("RideOpen")
                cover(True)
                pair("Ride")
                frame("Reverse", 40, 90)
            elif label == "NoPrints" and h == 40:
                # Diagnostic positions only. Never show the final route mask
                # as evidence of tracks forming at an earlier tick.
                if self.moving:
                    for tick in range(208, 309):
                        self.place(tick)
                        frame(f"Move{tick}", 40, yaw, moving=True)
                for tick in self.checks:
                    self.place(tick)
                    frame("Tick" + str(tick), 40, yaw)
                self.place(600)

        super().render(world, compare, retain, z)


def pressed(root, fallow):
    key = "Field" if fallow else "Road"
    folder = root / "Poses" / key / "Track"
    pins = json.loads(Path(__file__).with_name("ride_traces.json").read_bytes())[key]
    for name, digest in pins.items():
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Wrong contact input " + name)
    return folder


def record(root, fields, kit, dest, *, fallow=False, moving=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if dest.exists():
        raise FileExistsError(dest)
    route = till_study.drive_folder(root, fallow)
    fbx, pixels, count, seats = ride_material.inputs(
        kit, root / "Poses" / ("Field" if fallow else "Road"), route
    )
    mesh, tex = ride_material.install(fbx, pixels, count)

    def study(*args):
        result = Study(*args)
        result.installed = (mesh, tex, seats)
        result.moving = moving
        result.checks = (272, 280, 289, 296) if fallow else (231, 238, 239, 244, 246, 248, 255)
        return result

    till_study.record(root, fields, dest, fallow=fallow, study_type=study, route_from=pressed)
