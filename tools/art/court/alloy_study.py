"""Stationary fitted ADC tank at the Vale lane. Only run in a disposable Unreal project."""

from math import hypot

import os
from pathlib import Path

import unreal as ue

import alder_study
import alloy_material
import brew
import furrow_study
import gun_light
import gun_material
import gun_study
import reed_study
import silt_study
import till_study
import tread_material
from alloy_grade import Grade, PARK, RATE, fringe
from muzzle_gpu import transform
from course_study import V, full_detail
from gun_observe import verify
from ruin_fire_import import asset
from silt_inputs import HERE, KEYS, textures
from tread_grade import fit, on_mesh
from vale_map_digest import map_digests


def refine(component, grade, *, traffic=False, laid=None, margin=None):
    points, normals, faces, uv, colours = [], [], [], [], []
    ids, verge = {}, []

    def vertex(i, j):
        if (i, j) in ids:
            return ids[i, j]
        index = len(points)
        ids[i, j] = index
        x, y = i / RATE, j / RATE
        mm, apron, crown, lip = grade.node(i, j)
        points.append(V(100 * x, -100 * y, 100 * on_mesh(grade.z, x, y) + mm * .1))
        uv.append(ue.Vector2D(x / 1024, y / 1024))
        # A moving pass gets its own final tread layer. Do not darken it a
        # second time with the parked patch. In the sod study the alpha
        # channel carries flattened grass independently of the soil.
        if traffic:
            crown = round(.78 * crown * crown / 255)
        press = 0 if traffic else round(255 * grade.contact(x, y))
        if laid is not None:
            press = laid.get((i, j), 0)
        if margin is None:
            colours.append(ue.Color(r=apron, g=crown, b=lip, a=press))
        else:
            colours.append(ue.LinearColor(apron/255, crown/255, lip/255, press/255))
            verge.append(ue.Vector2D(*margin(x, y)))
        # Preserve the existing large-scale normal even at the boundary.
        offsets = ((-1, 0), (1, 0), (0, 1), (0, -1))
        h = [on_mesh(grade.z, x + dx, y + dy) + grade.node(i + dx, j + dy)[0] * .001 * RATE
             for dx, dy in offsets]
        n = (h[0] - h[1], h[2] - h[3], 2.)
        normals.append(V(*(a / hypot(*n) for a in n)))
        return index

    for y in range(furrow_study.N - 146, furrow_study.N + 210, 2):
        for x in range(furrow_study.E - 190, furrow_study.E + 190, 2):
            for tri in grade.tiles(x, y):
                faces.extend(vertex(i, j) for i, j in tri)
    ue.log(f"ALLOY {len(points)} vertices {len(faces) // 3} triangles for the whole study")
    if margin is None:
        component.create_mesh_section(0, points, faces, normals, uv, colours, [], False)
    else:
        component.create_mesh_section_linear_color(0, points, faces, normals, uv, verge, [], [], colours, [], False, False)


class Study(silt_study.Study):
    def scrub(self, batch, x, y, yaw, scale, z):
        batch.add_instance(transform(x, -y, self.grade.height(x, y) - .04, (scale,) * 3, -yaw))

    blades = scrub

    def arrange(self, z):
        self.grade = Grade((self.root / "lane.bin").read_bytes(), z)

    def fringe(self):
        groups = {}
        for name, x, y, a, w, h in fringe(self.grade):
            if name not in groups:
                mesh = full_detail(alder_study.DEST + "/SM_Reed_" + name)
                group = self.make_batch(mesh)
                group.set_cast_shadow(False)
                groups[name] = group
            level = self.grade.height(x, y)
            groups[name].add_instance(transform(x, -y, level, (w, .7 * w, h), -a))
        ue.log(f"ALLOY {sum(g.get_instance_count() for g in groups.values())} small verge clumps")

    def field(self, world, z, **planting):
        gun_light.daylight(world)
        reed_study.Study.meadow(self, self.data, z, height_at=lambda _, u, v: self.grade.height(u, v), **planting)
        alder_study.replace_plants(world)

        ground = self.ground.get_material(0)
        tread_material.connect(ground, self.maps["detail"], prefix="Lane",
                               surface=gun_light.RUTS, height=gun_light.HEIGHT)
        ue.MaterialEditingLibrary.recompile_material(ground)
        mid = self.ground.create_dynamic_material_instance(0, ground)
        for key, name in KEYS.items():
            mid.set_texture_parameter_value(name, self.maps[key])
            if mid.get_texture_parameter_value(name) != self.maps[key]:
                raise ValueError(name)
        mid.set_vector_parameter_value("LaneArea", ue.LinearColor(304, 720, 1.0 / 128, 0))
        mid.set_scalar_parameter_value("LaneAmount", 1.0)
        if mid.get_scalar_parameter_value("LaneAmount") != 1.0:
            raise ValueError("Lane overlay")

        return ground, mid

    def render(self, world, frame, armour, z):
        x, y, heading = PARK
        self.route = [(x, y, heading)]
        self.mask = b"\xff" * (4 * 1024 * 1024)
        ground, mid = self.field(world, z)
        vehicle = asset("/Game/Units/Vehicles/Run13/M_Vehicle_adc")
        gun_material.connect(vehicle)
        bed = fit(self.grade.height, x, y, heading)
        pos = V(100 * x, -100 * y, 100 * (bed.height + bed.low + .0175))
        hull = armour("Hull", pos, *bed.rotation(heading))
        if not hull.does_socket_exist("Turret"):
            raise ValueError("Turret ring")
        turret = armour("Turret", hull.get_socket_location("Turret"), -36 - 9.46)
        if hull.get_material(0) != vehicle or turret.get_material(0) != vehicle:
            raise ValueError("Expected intact Run 13 hull and turret")
        moving = turret.create_dynamic_material_instance(0, vehicle)
        moving.set_scalar_parameter_value("OnTurret", 1.)
        moving.set_scalar_parameter_value("GunPitch", 5.99)
        gear = gun_study.Study.fittings(self, hull)
        for batch, part in zip(gear, (hull, turret, turret), strict=True):
            owner = part.get_owner()
            pose = ue.Transform(location=owner.get_actor_location())
            angle = ue.Rotator(yaw=-90).combine(owner.get_actor_rotation())
            pose.set_editor_property("rotation", angle.quaternion())
            if not batch.update_instance_transform(0, pose, True, True, True):
                raise ValueError("Pannier attachment")

        def pair(label):
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for height in (150, 40):
                frame(label, height, -90)

        for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
            if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4:
                sun.set_actor_rotation(ue.Rotator(yaw=-52, pitch=-28), False)
        pair("Before")
        alloy_material.plate(vehicle)
        pair("Plate")
        refine(self.ground, self.grade)
        self.ground.set_material(0, mid)
        alloy_material.meadow(ground, self.maps["growth"])
        mid.set_vector_parameter_value("RootArea", ue.LinearColor(240, 672, 1.0 / 256, 0))
        mid.set_scalar_parameter_value("RootAmount", 1.)
        alloy_material.grass()
        self.fringe()
        pair("After")
        for key, angle in [("OriginalLight", -27), ("East", 68)]:
            for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
                if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4:
                    sun.set_actor_rotation(ue.Rotator(yaw=angle, pitch=-28), False)
            pair(key)


def layers_for(root, reopen, *, litter=None):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    repo = Path(os.environ["CONTENTION_REPO"]).resolve(strict=True)
    wanted = map_digests((repo / "data/maps/brodek_vale/map.json").read_bytes())
    files = textures(root.parent / "Fallow916Kit", HERE / "fallow_release.json", wanted)
    _, image, digest = verify(root.parent / "Gun916Kit", wanted)
    files["detail"] = image, "T_WestLane_" + digest[:16]
    layers, sprays = till_study.inputs(root.parent / "Till916Kit")
    if litter is not None:
        litter.extend(sprays)
    maps = silt_study.maps(files, reopen)
    maps["growth"] = silt_study.maps({"detail": layers["detail"]}, reopen)["detail"]
    return maps


def record(root, dest, *, reopen=False):
    trial = Study(layers_for(root, reopen), root)
    furrow_study.record(root, root.parent / "Organic", dest, travel=trial, prepare=trial.arrange)
