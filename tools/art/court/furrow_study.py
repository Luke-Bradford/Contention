"""Private Brodek Vale field comparison. Carry world coordinates into the game material."""

from pathlib import Path
import os
import json
import hashlib
from math import hypot
from random import Random
import struct

import unreal as ue
import brew
from course_study import full_detail, V, Rot, scene
from muzzle_gpu import transform
from vale_map_digest import map_digests

E, N = 381, 786


def record(root, organic, dest, *, travel=None, spacing=2, survey=None, prepare=None):
    if spacing not in (1, 2):
        raise ValueError("Expected one or two metre triangles")
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    src = Path(os.environ["CONTENTION_REPO"])
    plan = (src / "data/maps/brodek_vale/map.json").read_bytes()
    wanted = map_digests(plan)
    data = []
    for name in ("grade", "edges", "plants"):
        info = json.loads((organic / (name + ".json")).read_bytes())
        if info["map_sha256"] not in wanted:
            raise ValueError(name)
        data.append(info)
    grade, edges, plants = data
    path = organic / grade["file"]
    if (
        path.resolve(strict=True).parent != organic.resolve(strict=True)
        or grade["side"] != 2049
        or grade["spacing_m"] != 0.5
        or grade["channels"] != ["target_m", "weight"]
    ):
        raise ValueError("Vale grade layout")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != grade["sha256"] or len(raw) != 2049 * 2049 * 8:
        raise ValueError("Grade")

    # The original study uses target grade only, without the optional survey blend.
    # Sample the closest half-metre grid point. At exact quarter-metre
    # ties keep Python's round-to-even for the existing reference frames.
    def target_height(x, y):
        return struct.unpack_from("<f", raw, 8 * (round(2 * x) + 2049 * round(2 * y)))[0]

    z = target_height if survey is None else survey(plan, raw)

    if prepare is not None:
        prepare(z)

    def yard(component):
        pts, faces, normals, uv = [], [], [], []
        xs = range(E - 190, E + 191, spacing)
        for j, y in enumerate(range(N - 146, N + 211, spacing)):
            for i, x in enumerate(xs):
                k = len(pts)
                pts.append(V(100 * x, -100 * y, 100 * z(x, y)))
                uv.append(ue.Vector2D(x / 1024, y / 1024))
                normal = (z(x - 1, y) - z(x + 1, y), z(x, y + 1) - z(x, y - 1), 2.0)
                normals.append(V(*(v / hypot(*normal) for v in normal)))
                if i and j:
                    a = k - len(xs)
                    faces.extend((a - 1, a, k, a - 1, k, k - 1))
        c = component(None)
        mat = ue.load_asset("/Game/Environment/Vale/M_ValeGround")
        if not mat:
            raise ValueError("Load M_ValeGround first")
        c.create_mesh_section(0, pts, faces, normals, uv, [], [], False)
        c.set_material(0, mat)
        if travel is not None:
            travel.attach(c, component)
        batches = {}
        rng = Random(3312)

        def add(name, x, y, yaw, h):
            if abs(x - E) > 150 or not N - 93 < y < N + 122:
                return
            if name not in batches:
                base = (
                    "/Game/Environment/Dressing/Meshes/"
                    if name.startswith("hedge_")
                    else "/Game/Environment/Vale/Bough/"
                )
                mesh = full_detail(base + "SM_" + name)
                batches[name] = component(mesh), 0.02 * mesh.get_bounds().box_extent.z
            batch, ht = batches[name]
            if ht <= 0:
                raise ValueError(f"Empty plant bounds for {name}")
            scale = h / ht
            if travel is not None and name.startswith("shrub_"):
                travel.scrub(batch, x, y, yaw, scale, z)
            elif travel is not None and name.startswith("grass_"):
                travel.blades(batch, x, y, yaw, scale, z)
            else:
                batch.add_instance(transform(x, -y, z(x, y) - 0.055, (scale, scale, scale), -yaw))

        if travel is not None:
            travel.sow(add, wanted, plants["instances"], json.loads(plan)["trees"])

        for plant in plants["instances"]:
            name = ("grass_" if plant["kind"] in ("grass", "rush") else "shrub_") + str(rng.randrange(3))
            if plant["kind"] in ("fruit", "alder"):
                name = "tree_alder_0"
            add(name, plant["x"], plant["y"], plant["yaw"], plant["height"])
        for plant in edges["hedge"]:
            x, y = plant["xy"]
            add("hedge_" + str(rng.randrange(7)), x, y, plant["yaw"], plant["height"])
        for plant in json.loads(plan)["trees"]:
            k = "birch" if plant["asset"] == "tree_birch" else "oak"
            add(
                "tree_" + k + "_" + str(rng.randrange(2)), *plant["at"], rng.uniform(0, 6.28), plant["height_m"]
            )

    east, north = (E, N) if travel is None else travel.centre
    world, spawn, _, frame = scene(dest, surface=yard, origin=(east, -north, z(east, north)))

    def armour(name, position, yaw, pitch=0.0, roll=0.0):
        actor = spawn(ue.StaticMeshActor)
        mesh = actor.static_mesh_component
        mesh.set_mobility(ue.ComponentMobility.MOVABLE)
        mesh.set_static_mesh(full_detail("/Game/Units/Vehicles/SM_adc_mbt_" + name))
        mesh.set_forced_lod_model(1)
        actor.set_actor_location_and_rotation(position, Rot(yaw=yaw, pitch=pitch, roll=roll), False, True)
        return mesh

    if travel is not None:
        travel.render(world, frame, armour, z)
        return

    x, y = 376, 789.45
    hull = armour("Hull", V(100 * x, -100 * y, 100 * z(x, y) - 5), -11.4)
    if not hull.does_socket_exist("Turret"):
        raise ValueError("Turret")
    armour("Turret", hull.get_socket_location("Turret"), -36)
    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    for h in (40, 150):
        frame("Field", h, -90)
