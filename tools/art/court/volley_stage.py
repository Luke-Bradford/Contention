"""Locked Cycles camera, road, moving metal and reflected light for both takes."""

from pathlib import Path
from math import exp, sin
import sys
import json

import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junction_stage import camera, deps, prune, sun
from junction_verge import dress
from vale_take_stage import depth_pass, record
from vale_take_land import profile
from vale_take_yard import lawn, shoulder, crossing


def casts(sc, vehicle):
    from armour_motion import digest, SOURCE
    from exchange_effects import lamp

    if digest(vehicle) != SOURCE:
        raise ValueError("Changed Motorpool source")
    with bpy.data.libraries.load(str(vehicle)) as (src, dst):
        dst.objects = [
            k
            for k in src.objects
            if k.startswith(
                (
                    "Recessed wheels",
                    "Linked tread",
                    "Fixed |",
                    "Moving |",
                    "Draped open mesh",
                    "Hatch | Shut",
                    "Hatch surround",
                    "turret_pivot",
                )
            )
            or k == "weapon"
        ]
    items = [ob for ob in dst.objects if ob.get("motorpool")]
    for ob in items:
        sc.collection.objects.link(ob)
        ob.hide_render = False
    sc.view_layers[0].update()
    rest = {ob: ob.matrix_world.copy() for ob in items if ob.parent is None}
    if len(rest) != 6:
        raise ValueError("Check rig")
    (pivot,) = [o for o in rest if o.name.startswith("turret_pivot")]
    (source,) = [o for o in items if o.name == "weapon"]
    points = [source.matrix_local @ v.co for v in source.data.vertices]
    end = max(v.x for v in points)
    rim = [v for v in points if v.x > end - 0.001]
    tip = sum(rim, Vector()) / len(rim)
    road = sc.objects["SM_ValeStreet"]
    tree = BVHTree.FromObject(road, bpy.context.evaluated_depsgraph_get())
    inv = road.matrix_world.inverted()
    rigs = []
    for i, (x, y, heading, turn) in enumerate(
        [
            (506.37, 557.6, 1.72, 1.09),
            (503.98, 568.1, 1.85, 0.71),
            (502.11, 579.1, 1.73, 1.24),
            (499.56, 589.4, 1.83, 1.38),
        ]
    ):
        hit = tree.ray_cast(inv @ Vector((x, y, 16)), Vector((0, 0, -1)), 7)[0]
        if hit is None:
            raise ValueError("Outside road")
        base = Matrix.Translation(road.matrix_world @ hit) @ Matrix.Rotation(
            heading, 4, "Z"
        )
        group = {o: o.copy() for o in items} if i else {o: o for o in items}
        if i:
            for ob, new in group.items():
                sc.collection.objects.link(new)
                if ob.parent:
                    new.parent = group[ob.parent]
        yaw = rest[pivot] @ Matrix.Rotation(turn, 4, "Z")
        pose = yaw @ tip
        axis = (base @ yaw).to_3x3().col[0].normalized()
        pos = base @ pose
        light = lamp(sc, "Return", pos + axis * 0.75, (1, 0.49, 0.15), 1.14)
        rigs.append(
            (
                base,
                group,
                yaw,
                light,
                dict(centre=list(base.translation), start=list(pos), axis=list(axis)),
            )
        )

    def place(f):
        kick = sin(f * 0.78) * exp(-0.255 * f) if f < 12 else 0
        for base, group, yaw, light, data in rigs:
            axis = Vector(data["axis"])
            lift = Matrix.Translation(-0.126 * kick * axis)
            spring = Matrix.Rotation(-0.024 * kick, 4, Vector((-axis.y, axis.x, 0)))
            for o, m in rest.items():
                if o.name.startswith(("Linked tread", "Recessed wheels")):
                    group[o].matrix_world = base @ m
                else:
                    group[o].matrix_world = (
                        lift @ base @ spring @ (yaw if o == pivot else m)
                    )
            light.energy = {0: 1810, 1: 795, 2: 208, 3: 42}.get(f, 0)
        sc.view_layers[0].update()
        return [
            dict(data, tip=list(group[pivot].matrix_world @ tip))
            for _, group, _, _, data in rigs
        ]

    return place


def draw(court, out, h, samples, frames):
    from exchange import weather

    bpy.ops.wm.open_mainfile(
        filepath=str(court / "Organic/ValeOrganic.blend"),
        load_ui=False,
        use_scripts=False,
    )
    sc = bpy.context.scene
    prune(sc, 235 if h == 150 else 106)
    sc.render.engine = "CYCLES"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = (
        1280,
        720,
        100,
    )
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = 3
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_animated_seed = False
    sc.cycles.seed = 916
    weather(sc)
    dress(sc)
    sun(sc, "sun")
    profile(sc)
    lawn(sc)
    shoulder(sc)
    crossing(sc)
    camera(sc, h)
    place = casts(sc, court / "Field/Motorpool/Yard/adc_mbt.blend")
    out.mkdir()
    files = depth_pass(sc, out)
    for f in frames:
        sources = place(f)
        label = str(f)
        rec = record(sc, h)
        rec["casts"] = sources
        (out / (label + ".json")).write_text(json.dumps(rec, indent=2), encoding="utf8")
        files.directory = str(out / label)
        sc.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)
        (path,) = (out / label).glob("*Depth*.exr")
        image = bpy.data.images.load(str(path), check_existing=False)
        buf = np.empty(len(image.pixels), "f")
        image.pixels.foreach_get(buf)
        z = buf.reshape(720, 1280, -1)[::-1, :, 0].copy()
        bpy.data.images.remove(image)
        if not np.isfinite(z).all() or z.min() <= 0:
            raise ValueError("Depth")
        np.save(out / ("z" + label + ".npy"), z, allow_pickle=False)


if __name__ == "__main__":
    home, vehicles, street, fire, root, name, height, samples, *frames = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    sys.path.append(str(Path(fire).resolve(strict=True)))
    deps(Path(vehicles).resolve(strict=True), Path(street).resolve(strict=True))
    draw(
        Path(home).resolve(strict=True),
        Path(root).resolve(strict=True) / name,
        int(height),
        int(samples),
        list(map(int, frames)),
    )
