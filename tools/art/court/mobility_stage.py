"""Matched takes for the existing junction. Only the local motion and fallout change."""

import json
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector, Quaternion
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junction_stage import LEAD, assemble, prune, deps, sun
from junction_clock import BACK
from mobility import (
    REGION,
    FOCUS,
    ANGLE,
    FIRST,
    CONTACT,
    SETTLE,
    LAST,
    FALLEN,
    TAKES,
    VIEWS,
    through,
    verify,
)


def strips(sc, folder, h, *, variant="mobility"):
    from armour_bake import ROT
    from armour_motion import travel

    spec = verify(folder, variant=variant)
    samples = json.loads((folder / "poses.json").read_bytes())
    shader = bpy.data.materials.new("Released shoes")
    shader.use_nodes = True
    tree = shader.node_tree
    pigment = tree.nodes.new("ShaderNodeVertexColor")
    surface = tree.nodes["Principled BSDF"]
    surface.inputs["Roughness"].default_value = 0.71
    surface.inputs["Metallic"].default_value = 0.43
    tree.links.new(pigment.outputs[0], surface.inputs[0])

    def load(key):
        name = key + ("_far" if h == 150 else "")
        path = folder / ("SM_adc_mbt_" + variant + "_" + name + ".fbx")
        bpy.ops.wm.fbx_import(
            filepath=str(path), import_colors="LINEAR", use_anim=False
        )
        (ob,) = bpy.context.selected_objects
        ob.data.materials[0] = shader
        if len(ob.data.vertices) != spec["pieces"][name]["vertices"]:
            raise ValueError("Reimport mismatch")
        return ob

    core, drop = load("anchor"), load("strip")
    base = LEAD @ ROT.inverted()
    drop.matrix_world = base
    merged = np.array([v.co[:] for v in drop.data.vertices]).reshape(len(FALLEN), -1, 3)
    original = sc.objects["Linked tread"]

    def pose(f):
        original.hide_render = f >= CONTACT
        core.hide_render = drop.hide_render = f < CONTACT
        if f < CONTACT:
            return
        core.matrix_world = (
            LEAD @ Matrix.Translation((travel(f), 0, 0)) @ ROT.inverted()
        )
        current = samples[min(SETTLE, f) - CONTACT]
        if f >= SETTLE:
            points = merged
        else:
            rotation = np.array([Quaternion(row[3:]).to_matrix() for row in current])
            offset = np.array([row[:3] for row in current])
            points = merged @ rotation.transpose(0, 2, 1) + offset[:, None, :]
        if f == CONTACT:
            # Compare all source vertices that survive in this detail level.
            initial = np.array([v.co[:] for v in original.data.vertices]).reshape(
                94, 60, 3
            )
            expected = initial[list(FALLEN), : points.shape[1]]
            actual = points @ np.array(ROT.to_3x3()) - np.array([travel(f), 0.0, 0.0])
            if np.max(abs(expected - actual)) > 0.00004:
                raise ValueError("Part jumps at release")
        drop.data.vertices.foreach_set("co", points.astype("f").ravel())
        drop.data.update()

    return pose


def motion(sc, h):
    from armour_motion import travel
    from armour_roll import roller

    base = LEAD
    from armour_motion import partition

    count = len(partition(10780)["frame"])
    (shell,) = [
        ob
        for ob in sc.objects
        if ob.name.startswith("Break frame") and len(ob.data.polygons) == count
    ]
    objects = [shell, sc.objects["Wear centre"], sc.objects["turret_pivot"]]
    objects.extend(o for o in sc.objects if o.name.startswith("Scuff"))
    if h == 150:
        objects.append(sc.objects["SM_adc_mbt_cladding_far_bare"])
    drive = {}
    # Rollers need unposed source coordinates. Called before the first pose.
    for name in ("Linked tread", "Recessed wheels"):
        for suffix in ("", ".001"):
            ob = sc.objects[name + suffix]
            drive[ob] = roller(ob)

    def pose(f):
        if f <= CONTACT:
            return
        x = through(f)
        # Release is common to both clips. Remove the sustained tilt and
        # offset only the still-attached geometry. Leave the panels on the road.
        correction = min(1.0, (f - CONTACT) / 23.0)
        advance = (
            base
            @ Matrix.Translation((x, 0, 0.102 * correction + 0.0024 * x))
            @ Matrix.Rotation(-0.041 * correction, 4, "X")
            @ Matrix.Translation((-travel(f), 0, 0))
            @ base.inverted()
        )
        centre = base @ Vector((travel(f), 0, 0))
        if any((ob.matrix_world.translation - centre).length > 3.6 for ob in objects):
            raise ValueError("Wrong assembly near frame " + str(f))
        for ob in objects:
            ob.matrix_world = advance @ ob.matrix_world
        for ob, update in drive.items():
            update(x)
            ob.matrix_world = base @ Matrix.Translation((x, 0, 0.0024 * x))

    return pose


def look(sc, h):
    angle = ANGLE
    focus = Vector(FOCUS)
    eye = Vector((np.cos(angle) * BACK[h], np.sin(angle) * BACK[h], h))
    cam = sc.camera
    cam.location = focus + eye
    cam.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()


def render(court, h, take, name, samples, frames, proof=False):
    if (
        take not in TAKES
        or h not in VIEWS
        or (proof and not frames)
        or not name.isidentifier()
        or samples < 1
        or any(f < FIRST or f > LAST for f in frames)
    ):
        raise ValueError("Camera, directory, shot or frame")
    first = FIRST if take == "hold" else CONTACT
    selected = frames or range(first, LAST + 1)
    if any(a >= b for a, b in zip(selected, selected[1:])):
        raise ValueError("Ascending frames required")
    root = court / "Organic/Mobility"
    out = root / name
    out.mkdir(exist_ok=False)
    sc, pose, _, _ = assemble(court, h, "sun", samples)
    from mobility_lane import ruts

    ruts(sc)
    move = strips(sc, root / "Kit", h) if take == "hold" else motion(sc, h)
    air = sc.objects["Airborne target"].data
    flow = root / ("wake_" + take)
    if h == 150 and not proof:
        if take == "hold" and not frames:
            pose(FIRST)
            move(FIRST)
            look(sc, h)
            sc.render.filepath = str(out / "base.png")
            bpy.ops.render.render(write_still=True, scene=sc.name)
        prune(sc, 99)
        x, y, w, height = REGION
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
        r.border_min_y, r.border_max_y = (
            (720 - y - height + 0.25) / 720,
            (720 - y + 0.25) / 720,
        )
    changed = False
    for f in selected:
        if f >= CONTACT:
            if not changed:
                air.filepath = str(flow / f"target_{CONTACT:04}.vdb")
                air.frame_start = CONTACT
                air.frame_offset = CONTACT - 1
                air.frame_duration = LAST - CONTACT + 1
                changed = True
            if not (flow / f"target_{f:04}.vdb").is_file():
                raise FileNotFoundError(f)
        pose(f)
        move(f)
        look(sc, h)
        # The internal lighting check uses the full field at both heights.
        # Keep these paired stills off the lightweight film page.
        for sky in ("sun", "cloud") if proof else ("sun",):
            if proof:
                sun(sc, sky)
            prefix = sky + "-" if proof else ""
            sc.render.filepath = str(out / f"{prefix}{f:04}.png")
            bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    court, vehicle, street, h, take, name, samples, *frames = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    deps(Path(vehicle).resolve(), Path(street).resolve())
    proof = frames[:1] == ["proof"]
    if proof:
        frames = frames[1:]
    render(
        Path(court).resolve(),
        int(h),
        take,
        name,
        int(samples),
        list(map(int, frames)),
        proof,
    )
