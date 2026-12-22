"""Staging only. Preserve Vale stem transforms, passage and mount."""

from hashlib import sha256
import json
from math import cos, sin
from pathlib import Path

import unreal as ue

import alder_import
from brew import private_stage
from course_study import full_detail
import strike_study
from thicket_ground import Headland, LAID, PASTURE, drift, grass, margin
from thicket_seat import seat
from muzzle_gpu import transform
from vale_hauler_import import import_part

DEST = "/Game/Bench/Court/Headland"


def supports(folder):
    raw = (folder / "supports.json").read_bytes()
    if sha256(raw).hexdigest() != json.loads(Path(__file__).with_name("thicket_release.json").read_bytes())["supports"]:
        raise ValueError("Changed ground supports")
    return json.loads(raw)


def install(root, folder):
    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(root, stage)
    if (stage / "Content" / DEST.removeprefix("/Game/")).exists() or ue.EditorAssetLibrary.does_directory_exist(DEST):
        raise FileExistsError(DEST)
    supports(folder)
    jobs = alder_import.inputs(folder, release="thicket_release.json")
    mat = ue.load_asset(alder_import.DEST + "/M_Alder_Bough")
    if not mat or any(slot != "Bough" for _, _, slot in jobs):
        raise ValueError("Expected Alder boughs")
    for path, record, _ in jobs:
        report = import_part(path, record, mat, DEST)
        if report["triangles"] != record["triangles"] or report["materials"] != [mat.get_path_name()]:
            raise ValueError(path)


class Bank(strike_study.Passage):
    pasture = PASTURE
    laid = LAID

    def sow(self, add, wanted, plants, trees):
        super().sow(add, wanted, plants, trees)
        # Keep the original stools but replace the circular skirts. The
        # meadow still lays down the same seeded grass before the shrubs.
        self.margin = Headland(self.hedges, self.bushes, self.canopies)
        self.standards = {(part["xy"][0], part["xy"][1]): part for part in self.hedges
                          if part["tree"] and 254 < part["xy"][0] < 480 and 710 < part["xy"][1] < 866}
        self.shoots = margin(self.hedges, self.bushes, self.canopies, self.grade)
        self.hedges, self.bushes, self.canopies = (), (), ()

    def field(self, world, z, **planting):
        # Keep the uncut seed positions for the shoulder scatter below.
        rows = self.data["instances"]
        self.data["instances"] = list(grass(rows))
        try:
            ground, mid = super().field(world, z, **planting)
        finally:
            self.data["instances"] = rows
        self.oaks = {}
        hedge = []
        for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.StaticMeshActor):
            for batch in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
                current = batch.get_editor_property("static_mesh")
                if current and current.get_name().startswith("SM_hedge_"):
                    hedge.append(batch)
                if not current or current.get_name() not in ("SM_tree_oak_0", "SM_tree_oak_1"):
                    continue
                key = current.get_name()
                mesh = full_detail(DEST + "/" + key)
                count = batch.get_instance_count()
                batch.set_static_mesh(mesh)
                if batch.get_instance_count() != count or batch.get_editor_property("static_mesh") != mesh:
                    raise ValueError("Lost a canopy")
                self.oaks[key] = batch
        self.stump = full_detail("/Game/Environment/Dressing/Meshes/SM_stump_0")
        self.stump.get_bounds()
        for key in self.oaks:
            for suffix in ("_far", "_down", "_far_down"):
                full_detail(DEST + "/" + key + suffix).get_bounds()
        if len(self.oaks) != 2:
            raise ValueError("West lane needs both crowns")
        # A tree flag denotes a standard growing out of an ordinary
        # hedge stool. Scaling a whole stool to tree height closes gaps.
        for batch in hedge:
            for i in range(batch.get_instance_count()):
                pose = batch.get_instance_transform(i, world_space=True)
                p = pose.translation
                x, y = round(.01*p.x, 3), round(-.01*p.y, 3)
                part = self.standards.pop((x, y), None)
                if not part:
                    continue
                height = part["height"]
                w = pose.scale3d.x * 1.73/height
                level = self.grade.height(x, y)-.055
                small = transform(x, -y, level, (w, w, w), -part["yaw"])
                if not batch.update_instance_transform(i, small, True, True, True):
                    raise ValueError("Hedge transform")
                s = height/15.4
                self.oaks["SM_tree_oak_0"].add_instance(transform(x, -y, level, (s, s, s), -part["yaw"]))
        if self.standards:
            raise ValueError("Missing hedge standards")
        return ground, mid

    def contact(self, mask, route, x, y, width, woody):
        # Include the seed heads leaning into the belts. Keep the stem
        # contact on woody shrubs and leave the soil pressure unchanged.
        return super().contact(mask, route, x, y, width if woody else width+.37, woody)

    def plant(self, batch, x, y, yaw, width, height, woody):
        if not woody:
            cover = drift(x, y)
            width *= .43 + .59*cover
            height *= .31 + .77*cover
        super().plant(batch, x, y, yaw, width, height, woody)

    def edge(self):
        super().edge()
        groups = {}
        for key, index, x, y, yaw, width, height in self.shoots:
            name = f"SM_Reed_{key}_{index}"
            woody = key in ("Briar", "Thorn")
            if name not in groups:
                groups[name] = self.make_batch(full_detail(alder_import.DEST + "/" + name))
                groups[name].set_cast_shadow(woody)
            self.plant(groups[name], x, y, yaw, width, height, woody)
        ue.log("THICKET " + str({name: g.get_instance_count() for name, g in groups.items()}))

    def distance(self, height):
        for key, batch in self.oaks.items():
            name = key + ("_far" if height == 150 else "")
            mesh = full_detail(DEST + "/" + name)
            if batch.get_editor_property("static_mesh") != mesh:
                count = batch.get_instance_count()
                batch.set_static_mesh(mesh)
                if batch.get_instance_count() != count or batch.get_editor_property("static_mesh") != mesh:
                    raise ValueError("Lost canopy at distance")

    def render(self, world, frame, armour, z):
        def compare(name, height, yaw, **args):
            self.distance(height)
            frame(name, height, yaw, **args)
        super().render(world, compare, armour, z)

    def fallen(self, folder, frame):
        """One static clearance fixture. Same two pivots, six cells south in this view."""
        samples = supports(folder)
        stumps = self.make_batch(self.stump)
        bounds = self.stump.get_bounds()
        down, remove = [], []
        for i, (x, y, h) in enumerate(((370, 804, 15.4), (407, 809, 18.5))):
            key = f"SM_tree_oak_{i}"
            batch = self.oaks[key]
            matches = []
            for j in range(batch.get_instance_count()):
                pose = batch.get_instance_transform(j, world_space=True)
                pos = pose.translation
                if abs(pos.x-100*x) < .1 and abs(pos.y+100*y) < .1:
                    matches.append((j, pose.scale3d.x))
            (index, scale), = matches
            pivot, a = seat(samples[key], self.grade.height, x, y, h, scale, 12.)
            ue.log(f"THICKET {key} {scale} at {pivot} tilt {a}")
            size = 5.*h*scale/(bounds.origin.z + bounds.box_extent.z)
            stumps.add_instance(transform(x, -y, pivot-.05*h*scale, (size,)*3))
            pose = transform(x, -y, pivot, (scale, scale, 12./(h*cos(a))))
            s, c = .5*sin(a/2), .5*cos(a/2)
            pose.set_editor_property("rotation", ue.Quat(s-c, c-s, c+s, c+s))
            remove.append((batch, index))
            group = self.make_batch(full_detail(DEST + "/" + key + "_down"))
            group.add_instance(pose)
            if group.get_instance_count() != 1:
                raise ValueError("Lost fallen mesh")
            down.append((group, key))
        for batch, index in remove:
            if not batch.remove_instance(index):
                raise ValueError("Standing oak left at fall")
        for h in (40, 150):
            self.distance(h)
            for group, key in down:
                group.set_static_mesh(full_detail(DEST + "/" + key + ("_far" if h == 150 else "") + "_down"))
            frame("Fall", h, -90, focus=(387, -799, self.grade.height(387, 799)))


def record(root, folder, dest, *, loaded, reopen=True):
    """Reopen the isolated west lane. Switch LOD by camera and compare both sun angles."""
    supports(folder)

    class Inspect(Bank):
        def render(self, world, frame, armour, z):
            super().render(world, frame, armour, z)

            def views(name, x, y, yaw):
                for height in (40, 150):
                    self.distance(height)
                    frame(name, height, yaw, focus=(x, -y, self.grade.height(x, y)))

            views("Oaks", 387, 805, -90)
            views("End", 320, 815, -90)
            views("Plate", 380, 790, 108)
            for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
                if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4:
                    sun.set_actor_rotation(ue.Rotator(yaw=-31, pitch=-33), False)
            views("Sun", 368, 785, -90)
            views("Reverse", 380, 790, 108)
            self.fallen(folder, frame)

    strike_study.record(root, dest, reopen=reopen, loaded=loaded, sod=True, study=Inspect)
