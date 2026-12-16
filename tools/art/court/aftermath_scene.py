"""Revisit the stopped lead vehicle from the game camera, after effects fade."""

import json
import sys
from math import cos, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_take_stage import build, deps, sun, record, depth_pass
from junction_stage import LEAD
from junction_clock import BACK, CENTRE, COUNT, SKIES
from mobility_stage import strips
from mobility import CONTACT
from vale_take_yard import lawn, shoulder, crossing

from aftermath_surface import ash, scratch

from aftermath_clock import PATCH, ANGLES, END, CASES


def kit(sc, court, h):
    new = strips(sc, court / "Organic/Aftermath/Kit", h, variant="aftermath")
    sets = {}
    for key in ("aftermath", "mobility"):
        sets[key] = [
            sc.objects["SM_adc_mbt_" + key + "_" + part + ("_far" if h == 150 else "")]
            for part in ("anchor", "strip")
        ]

    def pose(f, case):
        new(f)
        for key, parts in sets.items():
            for ob in parts:
                ob.hide_render = case != key or f < CONTACT

    return pose


def choices(sc, court, h, pose):
    from deck_scene import wreck, road
    from armour_bake import ROT
    from armour_motion import travel

    select = kit(sc, court, h)
    pose(CONTACT)
    select(CONTACT, "aftermath")
    names = [
        "Break frame.001",
        "Break rear",
        "Break middle",
        "Break forward",
        "Break lid",
        "Linked tread",
        "Linked tread.001",
        "Recessed wheels",
        "Recessed wheels.001",
        "turret_pivot",
        "Scuff0",
        "Scuff1",
        "Scuff2",
    ]
    if h == 150:
        from armour_far import STATES

        names.extend("SM_adc_mbt_cladding_far_" + k for k in STATES)
    parts = [sc.objects[n] for n in names]
    upper = list(sc.objects["turret_pivot"].children_recursive)
    pose(0)
    offset = LEAD @ Matrix.Translation((-travel(0), 0, 0)) @ LEAD.inverted()
    parked = [(ob, offset @ ob.matrix_world, ob.hide_render) for ob in parts]
    pose(COUNT - 1, True)
    normal = [(ob, ob.matrix_world.copy(), ob.hide_render) for ob in parts + upper]
    wear = sc.objects["Wear centre"]
    at = wear.matrix_world.copy()
    base = LEAD @ ROT.inverted()
    road(sc, court, base)
    stain = sc.objects["Stain centre"]
    before = set(sc.objects)
    wreck(sc, court / "Organic", h, base)
    added = set(sc.objects) - before
    if len(added) != 1:
        raise ValueError(
            f"Expected one burnt shell for {h} m, got {sorted(ob.name for ob in added)}"
        )
    (hull,) = added
    ash(hull)
    marks = scratch(sc)
    away = Matrix.Translation((0, 0, 1000))
    hidden = Matrix.Translation((1000, 0, 0))

    def show(case):
        for ob, matrix, hide in normal:
            if not ob.parent:
                ob.matrix_world = matrix
            ob.hide_render = hide
        select(COUNT - 1, case)
        marks(case, COUNT - 1)
        hull.hide_render = case != "burnt"
        stain.matrix_world = hidden if hull.hide_render else base
        wear.matrix_world = away if case == "parked" else at
        if case == "parked":
            for ob, matrix, hide in parked:
                ob.matrix_world = matrix
                ob.hide_render = hide
        if case == "burnt":
            for ob in parts + upper:
                ob.hide_render = True
        sc.view_layers[0].update()

    return show


def frame(sc, h, name):
    focus = Vector(CENTRE) if name == "street" else LEAD.translation
    a = ANGLES[name]
    cam = sc.camera
    cam.location = focus + Vector((cos(a) * BACK[h], sin(a) * BACK[h], h))
    cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.view_layers[0].update()


def shot(sc, files, out, label):
    folder = out / ("z" + label)
    folder.mkdir()
    files.directory = str(folder)
    sc.render.filepath = str(out / (label + ".png"))
    bpy.ops.render.render(write_still=True, scene=sc.name)
    (path,) = folder.glob("*Depth*.exr")
    img = bpy.data.images.load(str(path), check_existing=False)
    buf = np.empty(len(img.pixels), "f")
    img.pixels.foreach_get(buf)
    w, height = img.size
    z = buf.reshape(height, w, -1)[::-1, :, 0].copy()
    bpy.data.images.remove(img)
    if not np.isfinite(z).all() or z.min() <= 0:
        raise ValueError("Missing depth")
    np.save(out / ("z" + label + ".npy"), z, allow_pickle=False)


def motion(sc, pose, court, out, h):
    from junction_stage import prune

    if h == 150:
        prune(sc, 99)
    select = kit(sc, court, h)
    marks = scratch(sc)
    files = depth_pass(sc, out)
    x, y, w, height = PATCH[h]
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
    r.border_min_y, r.border_max_y = (
        (720 - y - height + 0.25) / 720,
        (720 - y + 0.25) / 720,
    )
    for f in range(CONTACT, END):
        pose(f)
        select(f, "aftermath")
        marks("aftermath", f)
        sc.view_layers[0].update()
        rec = record(sc, h)
        if f == CONTACT:
            first = rec
            (out / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")
        if first != rec:
            raise ValueError("Camera shifted")
        shot(sc, files, out, f"{f:04}")


def draw(court, out, h, samples, skies):
    if (
        h not in PATCH
        or not skies
        or skies != ["move"]
        and not set(skies) <= set(SKIES)
    ):
        raise ValueError("Invalid view")
    out.mkdir()
    sc, pose = build(court, h, samples)
    if skies == ["move"]:
        return motion(sc, pose, court, out, h)
    pose(0)
    lawn(sc)
    shoulder(sc)
    crossing(sc)
    show = choices(sc, court, h, pose)
    files = depth_pass(sc, out)
    for sky in skies:
        sun(sc, sky)
        for name in ANGLES:
            frame(sc, h, name)
            rec = record(sc, h)
            stem = f"{sky}_{name}"
            (out / (stem + ".json")).write_text(
                json.dumps(rec, indent=2), encoding="utf8"
            )
            for case in CASES:
                show(case)
                if rec != record(sc, h):
                    raise ValueError("Camera moved")
                shot(sc, files, out, stem + "_" + case)


if __name__ == "__main__":
    court, v, s, f, out, h, samples, *skies = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(f).resolve(strict=True)))
    deps(Path(v).resolve(strict=True), Path(s).resolve(strict=True))
    draw(
        Path(court).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        int(samples),
        skies,
    )
