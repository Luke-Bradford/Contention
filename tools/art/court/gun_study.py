"""Staging only. Place the observed subject on Vale, at nominal level elevation."""

from math import cos, radians, sin

import unreal as ue
import brew
from course_study import full_detail
import gun_material
import gun_light
from pannier_import import DEST
import furrow_study
from gun_observe import read, verify
from vale_map_digest import map_digests
from pathlib import Path
import import_vale_ground as importer
from muzzle import SAMPLES, barrel, pose
from muzzle_gpu import check_tips, set_data, transform
from muzzle_import import ROOT, asset
import till_study
from tread_grade import fit, on_mesh


class Study:
    centre = (370, 789)

    def __init__(self, groups, root, detail, sprays):
        self.root, self.detail, self.sprays = root, detail, sprays
        self.groups = groups

    def attach(self, component, make_batch):
        self.make_batch = make_batch
        self.ground = component

    def sow(self, add, wanted, plants, trees):
        gun_light.plants(self, self.root, wanted, plants, trees)

    def scrub(self, batch, x, y, yaw, scale, z):
        batch.add_instance(transform(x, -y, on_mesh(z, x, y) - 0.04, (scale,) * 3, -yaw))

    blades = scrub

    def fittings(self, hull):
        gear = []
        for name in ("Carrier", "Cage", "Load"):
            batch = self.make_batch(full_detail(DEST + "/SM_Pannier_" + name))
            batch.set_num_custom_data_floats(6)
            batch.set_forced_lod_model(1)
            i = batch.add_instance(ue.Transform(location=hull.get_owner().get_actor_location()))
            set_data(batch, i, (0.17 if name == "Carrier" else 0.35, 0, 0, 0, 0, 0))
            gear.append(batch)
        return gear

    def discharge(self, turret, state, z):
        if not state.shot or state.lost:
            raise ValueError("Missing trigger")
        _, tip = barrel("adc_mbt", bool(state.stopped), state.pitch)
        loc = turret.get_owner().get_actor_transform().transform_location(ue.Vector(*[v * 100 for v in tip]))
        x, y = loc.x / 100, loc.y / 100
        yaw = radians(state.aim)

        def world_xy(u, v):
            return x + u * cos(yaw) - v * sin(yaw), y + u * sin(yaw) + v * cos(yaw)

        def ground(east, south):
            return on_mesh(z, east, -south)

        floor = ground(x, y)
        heights = [ground(*world_xy(u, v)) - floor for u, v in SAMPLES]
        batches = []
        for kind in ("Lift", "Jet"):
            centre, size, values = pose(kind, 0.0, "dry_grass", state.seed, heights if kind == "Lift" else ())
            batch = self.make_batch(asset("/Engine/BasicShapes/Cube"))
            batches.append(batch)
            batch.set_cast_shadow(False)
            batch.set_material(0, asset(ROOT + "/M_" + kind))
            batch.set_num_custom_data_floats(len(values))
            u, v, w = centre
            level = floor if kind == "Lift" else loc.z / 100
            i = batch.add_instance(transform(*world_xy(u, v), level + w, size, yaw))
            set_data(batch, i, values)
        ue.log(f"GUN observed Shot at tick {state.tick}, muzzle {loc}")

        def advance(age):
            for batch, kind in zip(batches, ("Lift", "Jet"), strict=True):
                _, _, data = pose(kind, age, "dry_grass", state.seed, heights if kind == "Lift" else ())
                set_data(batch, 0, data)

        return batches, advance

    def render(self, world, frame, armour, z):
        def compare(name, yaw):
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (40, 150):
                frame(name, h, yaw)

        gun_light.field(self, world, z)
        for side in ("adc", "edp"):
            gun_material.connect(asset("/Game/Units/Vehicles/Run13/M_Vehicle_" + side))
        for group in self.groups:
            end = group[-1]
            suffix = "_Damaged" if end.stopped else ""
            bed = fit(lambda x, y: on_mesh(z, x, y), end.x, end.y, radians(-end.hull))
            pos = ue.Vector(100 * end.x, -100 * end.y, 100 * (bed.height + bed.low + .0175))
            hull = armour("Hull" + suffix, pos, *bed.rotation(radians(-end.hull)))
            gear = self.fittings(hull)
            turret = armour("Turret" + suffix, hull.get_socket_location("Turret"), end.aim)
            mid = turret.create_dynamic_material_instance(0, turret.get_material(0))
            if not mid:
                raise ValueError("No turret material")

            mid.set_scalar_parameter_value("OnTurret", 1.0)

            def place(row):
                turret.get_owner().set_actor_rotation(ue.Rotator(yaw=row.aim + row.correction), False)
                mid.set_scalar_parameter_value("GunPitch", row.pitch)
                mid.set_vector_parameter_value("SlideCm", ue.LinearColor(*[-100 * row.stroke * a for a in row.axis], 0))
                mid.set_scalar_parameter_value("GunLoss", row.jam)
                for batch, part in zip(gear, (hull, turret, turret), strict=True):
                    owner = part.get_owner()
                    pose = ue.Transform(location=owner.get_actor_location())
                    pose.set_editor_property("rotation", ue.Rotator(yaw=-90).combine(owner.get_actor_rotation()).quaternion())
                    if not batch.update_instance_transform(0, pose, True, True, True):
                        raise ValueError("Tank fittings")
                if abs(mid.get_scalar_parameter_value("GunPitch") - row.pitch) > 0.0001:
                    raise ValueError("Missing pitch control")

            yaw = -27 if end.lost else -90
            batches = []
            advance = None
            if end.stopped:
                place(next(s for s in group if s.shot))
                compare("Fitted", yaw)
                gun_light.daylight(world)
                compare("Shade", yaw)
                self.field_mat.set_scalar_parameter_value("LaneAmount", 1.0)
            for row in group:
                place(row)
                if row.shot:
                    compare("Aim", yaw)
                    batches, advance = self.discharge(turret, row, z)
                    fired_at = row.tick
                if advance is not None:
                    advance((row.tick - fired_at) / 20)
                    if row.tick - fired_at in (2, 6, 15):
                        compare("Fired" + str(row.tick - fired_at), yaw)
                if row.lost and row.tick == 1:
                    compare("Ready", yaw)
                if row.tick <= (12 if row.lost else 61):
                    frame(f"Move{row.seed}_{row.tick:03}", 40, yaw, moving=True)
            compare("Loss" if end.lost else "After", yaw)
            frame("Back" + str(end.seed), 40, 26)
            if end.lost:
                frame("Reverse", 40, 153)
            for batch in gear + batches:
                batch.clear_instances()
            turret.set_visibility(False, False)
            hull.set_visibility(False, False)


def record(root, dest):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    groups = read((root / "gun.txt").read_text())
    if dest.exists():
        raise FileExistsError(dest)
    verify(root / "Weather", map_digests(
        (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    ))
    check_tips()
    files, sprays = till_study.inputs(root.parent / "Till916Kit")
    importer.run()
    material = asset(importer.FOLDER + "/M_ValeGround")
    nodes = till_study.samples(material)
    maps = till_study.load_maps(files)
    for key, node in nodes.items():
        node.set_editor_property("texture", maps[key])
    ue.MaterialEditingLibrary.recompile_material(material)
    furrow_study.record(root, root.parent / "Organic", dest, travel=Study(groups, root, maps['detail'], sprays))
