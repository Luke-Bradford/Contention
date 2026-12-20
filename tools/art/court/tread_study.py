"""Compare the same recorded move with the tread layer disabled and enabled."""

import json
from random import Random
from math import radians, degrees
from muzzle_gpu import transform
from tread_grade import fit, on_mesh, pressure, scrub_contact, route_from
from tread_armour import dress

import unreal as ue
import brew
import furrow_study
import import_vale_ground as importer
import tread_material


def install(root, folder):
    """Fresh Reload project only. Build the original ground and a second material for the study."""
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if ue.EditorAssetLibrary.does_asset_exist(importer.FOLDER + "/M_ValeGround"):
        raise FileExistsError("Use a clean Vale ground destination")
    importer.run()
    tex = importer.import_texture(folder / "Tread.png", "T_StudyTreads", "mask")
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", True)
    tex.modify(True)
    if not ue.EditorAssetLibrary.save_loaded_asset(tex, False):
        raise RuntimeError("Tread mask")
    mat = ue.EditorAssetLibrary.duplicate_asset(
        importer.FOLDER + "/M_ValeGround", importer.FOLDER + "/M_StudyTreads"
    )
    if not mat:
        raise RuntimeError("Tread comparison material")
    tread_material.connect(mat, ue.load_asset(importer.FOLDER + "/T_ValeTraffic_Default"))
    ue.MaterialEditingLibrary.recompile_material(mat)
    mat.modify(True)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError("Tread material")


class Passage:
    centre = (370, 785)

    def __init__(self, folder):
        self.route = route_from((folder / "poses.txt").read_text())
        self.pose = self.route[-1]
        self.sward = folder / "sward.json"
        self.mask = (folder / "mask.rgba").read_bytes()
        if len(self.mask) != 1024 * 1024 * 4:
            raise ValueError("Bad sward window")
        self.lower = {}

    def attach(self, component, make_batch):
        self.make_batch = make_batch
        self.ground = component

    def sow(self, add, wanted, plants, trees):
        info = json.loads(self.sward.read_bytes())
        if info["map_sha256"] not in wanted:
            raise ValueError("Wrong grass map")
        # Small suckers occupy the same unworked sites as the taller tufts,
        # concentrated near existing scrub and the feet of real trees.
        rng = Random(7138)
        roots = [(p["x"], p["y"], 2.1) for p in plants if p["kind"] == "scrub"]
        roots.extend((*tree["at"], 4.3) for tree in trees)
        roots = [r for r in roots if 315 < r[0] < 421 and 747 < r[1] < 837]
        for k, x, y, a, h in info["instances"]:
            if (
                h > 0.27
                and rng.random() < 0.36
                and any((x - u) ** 2 + (y - v) ** 2 < radius**2 for u, v, radius in roots)
            ):
                # Keep suckers below the mature scrub and scale to local growth.
                add("shrub_" + str(rng.randrange(3)), x, y, a, min(0.86, h * rng.uniform(0.94, 1.55)))
            add("grass_" + str(int(k)), x, y, a, h)

    def scrub(self, batch, x, y, yaw, scale, z):
        h = on_mesh(z, x, y) - 0.045
        index = batch.add_instance(transform(x, -y, h, (scale, scale, scale), -yaw))
        force, heading = scrub_contact(x, y, self.route)
        if force > 0.0:
            pose = transform(
                x, -y, h, (scale, scale * (1.0 - 0.46 * force), scale * (1.0 - 0.39 * force)), -yaw
            )
            lean = ue.Rotator(pitch=-78.0 * force).combine(ue.Rotator(yaw=-degrees(heading)))
            pose.set_editor_property("rotation", lean.quaternion())
            self.lower.setdefault(batch, []).append((index, pose))

    def blades(self, batch, x, y, yaw, scale, z):
        height = on_mesh(z, x, y) - 0.012
        i = batch.add_instance(transform(x, -y, height, (scale, scale, scale), -yaw))
        force = pressure(self.mask, x, y)
        if force > 0.07:
            d = scale * (1 + 0.23 * force)
            pose = transform(x, -y, height, (d, d, scale * (1 - 0.87 * force)), -yaw)
            self.lower.setdefault(batch, []).append((i, pose))

    def render(self, world, frame, armour, z):
        x, y, a = self.pose
        bed = fit(lambda e, n: on_mesh(z, e, n), x, y, a)
        ue.log("Tread grade " + str(bed))
        # Run 13 pad bottoms sit 17.5 mm below the root. Seat the lowest
        # station on the surface, letting the others settle into the soil.
        base = bed.height + bed.low + 0.0175
        hull = armour("Hull", ue.Vector(100 * x, -100 * y, 100 * base), *bed.rotation(a))
        if not hull.does_socket_exist("Turret"):
            raise ValueError("Missing turret seat")
        turret = armour("Turret", hull.get_socket_location("Turret"), *bed.rotation(radians(36)))
        dress(self.make_batch, hull, turret)
        mat = ue.load_asset(importer.FOLDER + "/M_StudyTreads")
        tex = ue.load_asset(importer.FOLDER + "/T_StudyTreads")
        if not mat or not tex:
            raise ValueError("Missing tread trial")
        # First compare two unchanged passes to measure temporal variation.
        for name in ("Control", "Before", "After"):
            if name == "After":
                ue.log("Tread lowered roots " + str(sum(map(len, self.lower.values()))))
                for batch, changes in self.lower.items():
                    for k, (i, pose) in enumerate(changes):
                        if not batch.update_instance_transform(i, pose, False, k == len(changes) - 1, True):
                            raise RuntimeError("Failed vegetation update")
                mid = self.ground.create_dynamic_material_instance(0, mat)
                mid.set_texture_parameter_value("TreadMask", tex)
                mid.set_vector_parameter_value("TreadArea", ue.LinearColor(336, 752, 1.0 / 64, 0))
                mid.set_scalar_parameter_value("TreadAmount", 1.0)
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (40, 150):
                frame(name, h, -90)


def record(root, folder, dest):
    furrow_study.record(root, root.parent / "Organic", dest, travel=Passage(folder))
