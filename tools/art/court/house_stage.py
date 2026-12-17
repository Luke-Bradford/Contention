"""Render the second break and the damaged room in Vale. Inputs remain read-only."""

import json
from math import sin, cos
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street_stage import setup, site, fragments, cloud_material
from street_damage import digest, PARENT
from street_verify import verify
from house_clock import START, RISE, FPS, HIT, COUNT, CONTACT, HERE, FLAME, REGION
from house_fall import broken
from house_light import wear, lamps, material

SCENE = "a6a3d6768543bec6eccbfd275c15709297b7c10282fdeff65920193eeec51415"


def dust(sc, origin):
    rng = Random(714)
    r = rng.uniform
    mat = cloud_material((0.49, 0.365, 0.265))
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    cube.data.materials.append(mat)
    shapes = []
    for i in range(17):
        ob = cube if not i else bpy.data.objects.new("Plaster dust", cube.data)
        if i:
            sc.collection.objects.link(ob)
        p = origin + Vector(CONTACT)
        high = i < 11
        if high:
            p += Vector((0.08, r(-0.73, 0.74), r(-0.67, 0.64)))
        else:
            p += Vector((r(1.2, 4.04), r(-1.36, 1.41), -4.12))
        start = HIT + (i * 0.34 if high else r(20, 32))
        life = r(1.14, 2.41) if high else r(0.79, 1.34)
        vel = Vector((r(0.64, 3.51), r(-1.09, 2.04), r(-0.88, 1.16) if high else 0.15))
        shapes.append((ob, p, start, life, vel, r(0.74, 1.57), high))

    def pose(f, cold):
        for ob, p, start, life, vel, span, high in shapes:
            t = (f - start) / FPS
            ob.hide_render = cold or not 0 <= t < life
            if ob.hide_render:
                continue
            s = t / life
            ob.location = p + vel * (1 - (1 - s) ** 4) + Vector((0.33, 0.72, 0.23)) * t
            ob.rotation_euler = (0.24 * s, 0.43 * s if high else 0, vel.y + 0.32 * s)
            radius = span * (0.31 + 1.64 * s**0.41)
            ob.scale = (radius * 1.28, radius, radius * (0.84 if high else 0.37))
            ob.color = (1, 1, 1, (1 - s) ** 2 * 0.83)

    return pose


def embers(sc, origin):
    rng = Random(704)
    r = rng.uniform
    mat = bpy.data.materials.new("Embers")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.remove(tree.nodes["Principled BSDF"])
    fire = tree.nodes.new("ShaderNodeEmission")
    fire.inputs[0].default_value = (1.0, 0.207, 0.024, 1)
    fire.inputs[1].default_value = 9.1
    tree.links.new(fire.outputs[0], tree.nodes["Material Output"].inputs[0])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
    mesh = bpy.context.object.data
    mesh.materials.append(mat)
    bpy.data.objects.remove(bpy.context.object, do_unlink=True)
    flakes = []
    for i in range(178):
        ob = bpy.data.objects.new("Cinder", mesh)
        sc.collection.objects.link(ob)
        rises = i % 4 != 0
        p = origin + Vector(
            (r(5.3, 7.75), r(-5.14, -2.11), r(4.2, 6.69))
            if rises
            else (8.21, r(-5.4, -2.1), 3.5)
        )
        v = Vector(
            (r(0.18, 1.58), r(-0.18, 1.72), r(2.38, 5.81) if rises else r(0.04, 1.89))
        )
        flakes.append(
            (
                ob,
                r(FLAME + 17, COUNT),
                p,
                v,
                r(0.008, 0.029),
                r(0.34, 1.41),
                r(1, 6.3),
                rises,
            )
        )

    def pose(f, cold):
        for ob, birth, p, v, size, life, phase, rises in flakes:
            t = (f - birth) / FPS
            ob.hide_render = cold or not 0 <= t < life
            if ob.hide_render:
                continue
            ob.location = p + v * t
            if rises:
                ob.location += Vector(
                    (
                        0.26 * sin(t * 7 + phase),
                        0.16 * cos(t * 6 + phase),
                        -0.24 * t * t,
                    )
                )
            else:
                ob.location.z -= 4.905 * t * t
                if ob.location.z < origin.z + 0.14:
                    ob.hide_render = True
            ob.rotation_euler = (t * 7, t * 3, phase + 0.74 * t)
            ob.scale = Vector((0.67, 1.93, 0.53)) * size * (1 - t / life) ** 0.64

    return pose


def building(sc, root, far):
    folder = root / "HouseFire/Rooms"
    data = json.loads((HERE / "house_kit.json").read_bytes())
    if (
        data != json.loads((folder / "house_kit.json").read_bytes())
        or digest(folder / data["mask"]) != data["sha256"]
    ):
        raise ValueError("Stale room kit")
    name = PARENT + "_BothRoof" + ("_Far" if far else "")
    spec = next(r for r in data["meshes"] if r["name"] == name)
    old = sc.objects[PARENT + "_OpenRoof" + ("_Far" if far else "")]
    fbx = folder / (name + ".fbx")
    if digest(fbx) != spec["sha256"]:
        raise ValueError("Changed house")
    bpy.ops.wm.fbx_import(filepath=str(fbx), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.selected_objects
    ob.matrix_world = old.matrix_world.copy()
    for key in ("Weather", "Ridge"):
        ob[key] = old[key]
    for i, slot in enumerate(old.material_slots):
        ob.data.materials[i] = slot.material
    shade = wear(ob, folder / data["mask"])

    def pose(f, cold):
        ob.hide_render = f < HIT
        old.hide_render = f >= HIT
        shade(f, cold)

    return pose


def assemble(root, h, samples):
    if digest(root / "ValeOrganic.blend") != SCENE:
        raise ValueError("Vale stage changed")
    verify(root / "StreetDamage")
    sc = setup(root, h or 40, 1280, samples)
    sc.cycles.volume_step_rate = 1.22
    sc.cycles.volume_max_steps = 226
    sc.cycles.volume_bounces = 0
    far = h == 150
    sc.render.fps = FPS
    sc.frame_end = COUNT
    # Hold the earlier roof, road, turf and all their pieces at the end of the first scene.
    site(sc, root, far)(191)
    fragments(sc)(191)
    sc.view_layers[0].update()
    origin = sc.objects["west_6"].location.copy()
    floor, _ = broken(sc)
    actions = [
        building(sc, root, far),
        dust(sc, origin),
        lamps(sc, origin),
        embers(sc, origin),
    ]
    for column in (False, True):
        actions.append(material(sc, root / "HouseFire", origin, column))

    def pose(f, cold=False):
        if not 0 <= f < COUNT:
            raise ValueError(f)
        if not cold:
            for side, start in (("Room", START), ("Plume", RISE)):
                if (
                    f >= start
                    and not (
                        root
                        / "HouseFire"
                        / side
                        / "data"
                        / f"fluid_data_{f - start + 1:04}.vdb"
                    ).is_file()
                ):
                    raise ValueError("Incomplete cache " + side + " " + str(f))
        sc.frame_set(f)
        if h == 0:
            # The close pass moves across the opening to check depth and occlusion.
            a = f / (COUNT - 1)
            t = a * a * (3 - 2 * a)
            theta = -0.59 + 1.18 * t
            target = origin + Vector((6.7, -3.41, 4.56 + 1.07 * t))
            sc.camera.location = target + Vector(
                (cos(theta) * 12.26, sin(theta) * 12.26, 9.26 + 1.88 * t)
            )
            sc.camera.data.lens = 34.5
            sc.camera.rotation_euler = (
                (target - sc.camera.location).to_track_quat("-Z", "Y").to_euler()
            )
        floor(f)
        for act in actions:
            act(f, cold)

    return sc, pose


def render(root, h, name, samples, frames):
    if (h != 0 and h not in REGION) or not name.isidentifier() or samples <= 0:
        raise ValueError("Height, directory or samples")
    dest = root / "HouseFire" / name
    dest.mkdir(exist_ok=False)
    sc, pose = assemble(root, h, samples)

    def frame(f, label, cold=False):
        pose(f, cold)
        sc.render.filepath = str(dest / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)

    if frames:
        for key in frames:
            if key == "cold":
                frame(COUNT - 1, "cold", True)
            else:
                frame(int(key), f"{int(key):04}")
        return
    frame(0, "base")
    frame(COUNT - 1, "cold", True)
    # Only objects outside the dynamic region are baked into the static plate.
    ref = sc.objects["west_6"].location
    bpy.data.batch_remove(
        [
            o
            for o in sc.objects
            if o.type == "MESH"
            and o.parent is None
            and o.matrix_world.translation.length > 35
            and (o.matrix_world.translation - ref).length > 69
            and max(o.dimensions) < 40
        ]
    )
    if h == 0:
        for f in range(COUNT):
            frame(f, f"{f:04}")
        return
    x, y, w, height = REGION[h]
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
    r.border_min_y, r.border_max_y = (
        (720 - y - height + 0.25) / 720,
        (720 - y + 0.25) / 720,
    )
    frame(0, "0000")
    for f in range(HIT, COUNT):
        frame(f, f"{f:04}")


if __name__ == "__main__":
    folder, h, name, samples, *frames = sys.argv[sys.argv.index("--") + 1 :]
    render(Path(folder).resolve(), int(h), name, int(samples), frames)
