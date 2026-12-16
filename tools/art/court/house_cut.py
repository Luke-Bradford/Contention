"""Cut the west corner room independently or after either original west_6 event."""

from pathlib import Path
import sys
import json
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street_damage import (
    Chips,
    BRICK,
    BOARD,
    STONE,
    PARENT,
    PARENT_SHA,
    WASH_SHA,
    original,
    cut,
    digest,
)
from street_verify import verify
from street_finish import load
from court_fbx import save_json, write_fbx
from house_wear import coordinates, texture
from house_clock import CONTACT
from combat_atlas import png

WINDOW = [
    ((7.31, 0, 0), (1, 0, 0)),
    ((0, 0, 3.02), (0, 0, 1)),
    ((0, 0, 5.61), (0, 0, -1)),
    ((0, -6.40, 0), (0, 1, 0)),
    ((0, -4.28, 0), (0, -1, 0)),
    ((0, -6.03, 3.02), (0, 1, 0.81)),
    ((0, -4.88, 3.02), (0, -1, 0.84)),
    ((0, -6, 5.61), (0, 1, -1.19)),
    ((0, -4.71, 5.61), (0, -1, -1.23)),
]
STATES = {"LeftBay": None, "BothBays": "OpenBay", "BothRoof": "OpenRoof"}


def edges(single):
    c = Chips(714)
    r = c.rng.uniform
    if single:
        # The original isolated upper window needs a dark room behind it.
        c.block((3.22, -4.5, 4.52), (0.15, 4.69, 3.16), BOARD, rough=0)
        c.block((5.64, -4.81, 2.84), (4.84, 4.23, 0.15), BOARD, rough=0)
        c.block((5.64, -4.81, 5.81), (4.84, 4.23, 0.14), BOARD, rough=0)
        for y in (-6.46, -3.77):
            c.block((5.6, y, 4.49), (4.94, 0.14, 3.12), STONE, rough=0)
    for j in range(19):
        z = 3.065 + 0.137 * j
        left = max(-6.40, -6.03 - 0.81 * (z - 3.02), -6 - 1.19 * (5.61 - z))
        right = min(-4.28, -4.88 + 0.84 * (z - 3.02), -4.71 + 1.23 * (5.61 - z))
        for direction, y in [(1, left), (-1, right)]:
            if direction < 0 and not single and 3.43 < z:
                continue
            c.block(
                (8.145, y + direction * r(-0.106, 0.067), z),
                (0.42, r(0.14, 0.38), 0.148),
                c.rng.choice((BRICK, BRICK, STONE)),
                (0, r(-0.11, 0.13), r(-0.11, 0.12)),
            )
    for i in range(11):
        c.block((8.11, -6.05 + i * 0.136, r(3.01, 3.12)), (0.47, 0.15, 0.17), BRICK)
    # Sill splinters and the remains of the jamb on the corner pier.
    for j in range(6):
        length = r(0.12, 0.71)
        c.block(
            (r(7.89, 8.16), r(-6.15, -5.24), 3.11 + length * 0.34),
            (0.041, 0.064, length),
            BOARD,
            (r(-0.93, 0.42), r(-0.41, 0.98), r(0.21, 0.91)),
            0.035,
        )
    for j in range(42):
        c.block(
            (r(5.41, 7.91), r(-6.3, -4.75), r(3.0, 3.14)),
            (r(0.25, 0.46), 0.21, 0.18),
            c.rng.choice([BRICK, STONE, BOARD]),
            (r(-0.53, 0.31), r(-0.4, 0.32), r(-3.0, 3.0)),
        )
    return c.make("New masonry")


def torn_lining():
    """Thin irregular edges, cracked plaster and laths on the exposed loft."""
    c = Chips(917)
    r = c.rng.uniform
    # The short lengths projecting from the back wall are the remains of the ceiling.
    # Attach sheared laths and a few longer torn ends to that wall.
    pale = (0.39, 0.305, 0.211)
    dark = (0.064, 0.033, 0.014)
    for i in range(56):
        y = -5.71 + i * 0.125
        span = 0.13 + r(0.17, 1.56) * (0.5 + 0.43 * np.cos(y * 2.6))
        tilt = r(0.086, 0.43)
        c.block(
            (3.27 + 0.46 * span, y, 5.61 - 0.46 * span * np.sin(tilt)),
            (span, 0.118, 0.044),
            c.rng.choice([dark, BOARD, BOARD, pale]),
            (r(-0.06, 0.06), tilt, 0.008),
            0.032,
        )
    for i in range(14):
        y = r(-5.74, -0.1)
        length = r(0.17, 0.95)
        c.block(
            (3.342, y, 4.08 + 0.38 * length),
            (0.041, 0.11, length),
            BOARD,
            (r(-0.07, 0.06), 0.034, 0.017),
            0.044,
        )
    for i in range(265):
        # Small flecks clustering around ragged interior plaster breaks.
        y = r(-5.89, -0.40)
        h = 4.48 + 0.42 * np.sin(3 * y) + r(-0.4, 0.18)
        c.block(
            (3.314, y, h),
            (r(0.028, 0.075), r(0.035, 0.16), r(0.043, 0.135)),
            c.rng.choice([STONE, pale, BRICK]),
            (r(-0.5, 0.5), 0.044, 0.015),
            0.12,
        )
    for i in range(61):
        length = r(0.17, 0.89)
        y = r(-4.5, -1.0)
        c.block(
            (3.81 + 0.36 * length, y, 8.43 - 0.5 * length),
            (length, r(0.031, 0.093), 0.044),
            c.rng.choice([BOARD, dark, BOARD]),
            (r(-0.33, 0.36), r(0.63, 1.24), r(-0.23, 0.32)),
            0.046,
        )
    for i in range(110):
        y = r(-6.04, -0.67)
        c.block(
            (r(7.83, 8.29), y, r(3.025, 3.11)),
            (r(0.08, 0.24), r(0.071, 0.128), 0.05),
            c.rng.choice([STONE, BOARD, BRICK]),
            (r(-1, 1), r(-0.55, 0.33), r(-0.7, 0.82)),
            0.15,
        )
    return c.make("Laths and exposed plaster")


def heat_uv(mesh):
    centres = np.repeat(
        np.array([f.center[:] for f in mesh.polygons]),
        [f.loop_total for f in mesh.polygons],
        axis=0,
    )
    normals = np.repeat(
        np.array([f.normal[:] for f in mesh.polygons]),
        [f.loop_total for f in mesh.polygons],
        axis=0,
    )
    points = np.array([mesh.vertices[k.vertex_index].co[:] for k in mesh.loops])
    uv = coordinates(centres, points, normals)
    if not np.isfinite(uv).all() or uv.min() < 0 or uv.max() > 1:
        raise ValueError((uv.min(), uv.max()))
    mesh.uv_layers.new(name="RoomWear").data.foreach_set("uv", uv.astype("f").ravel())
    mesh.uv_layers.active_index = 0
    mesh.update()


def inspect(path, rec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fbx = path / (rec["name"] + ".fbx")
    if digest(fbx) != rec["sha256"]:
        raise ValueError(fbx)
    bpy.ops.wm.fbx_import(filepath=str(fbx), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.scene.objects
    m = ob.data
    m.calc_loop_triangles()
    if (
        not np.allclose(ob.matrix_world, np.eye(4), atol=0.00001)
        or len(m.loop_triangles) != rec["triangles"]
        or m.materials.keys() != rec["slots"]
        or m.uv_layers.keys() != ["UVMap", "UVMap.001", "ValeWash", "RoomWear"]
        or m.color_attributes["Color"].domain != "CORNER"
    ):
        raise ValueError("Bad house reimport " + ob.name)
    for channel in (2, 3):
        values = np.empty((len(m.loops), 2), "f")
        m.uv_layers[channel].data.foreach_get("uv", values.ravel())
        if not np.isfinite(values).all() or np.ptp(values, axis=0).min() < 0.45:
            raise ValueError("Missing UV " + str(channel))
    for p, d, limit, expect in [
        ((9, -5.42, 4.31), (-1, 0, 0), 1.4, False),
        ((9, -2.56, 4.29), (-1, 0, 0), 1.4, rec["state"] == "LeftBay"),
        ((9, -5.49, 1.56), (-1, 0, 0), 1.4, True),
        ((9, 2.1, 3.51), (-1, 0, 0), 1.4, True),
        ((6.05, -2.75, 10), (0, 0, -1), 3.01, rec["state"] != "BothRoof"),
        ((5.6, 3.71, 10), (0, 0, -1), 3.2, True),
    ]:
        if ob.ray_cast(p, d, distance=limit)[0] != expect:
            raise ValueError((rec["name"], p))
    return ob


def export(root, dest):
    verify(root / "StreetDamage")
    weather = json.loads((root / "Intact" / (PARENT + ".json")).read_bytes())["weather"]
    if weather["sha256"] != WASH_SHA or weather["uv"] != 2:
        raise ValueError("Original material")
    dest.mkdir(parents=True, exist_ok=False)
    records = []
    mask = dest / "T_west_6_RoomWear.png"
    png(mask, texture())
    for name, state in STATES.items():
        if state:
            kit = root / "StreetDamage/Kit"
            src = json.loads((kit / (PARENT + "_" + state + ".json")).read_bytes())
            ob = load(kit, src)
            # Ensure new corner debris uses the existing fracture slot.
            ob.data.materials[-1].name = "ValeFracture"
        else:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob = original(root)
        cut(ob.data, WINDOW)
        more = edges(not state)
        lining = torn_lining() if name == "BothRoof" else None
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        more.select_set(True)
        if lining:
            lining.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
        ob.name = PARENT + "_" + name
        heat_uv(ob.data)
        extra = dict(
            parent=PARENT_SHA, plot="west_6", weather=weather, state=name, wear_uv=3
        )
        rec = write_fbx(ob, dest, **extra)
        records.append(rec)
        ob = inspect(dest, rec)
        mod = ob.modifiers.new("Distant", "DECIMATE")
        mod.ratio = 0.265
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        # Collapse can leave coincident triangles which FBX drops on read.
        ob.data.validate()
        ob.data.update()
        ob.name += "_Far"
        far = write_fbx(ob, dest, **extra, near=rec["sha256"])
        inspect(dest, far)
        records.append(far)
        print(name, rec["triangles"], far["triangles"], flush=True)
    save_json(
        dest / "house_kit.json",
        dict(
            presentation_only=True,
            contact_m=CONTACT,
            mask=mask.name,
            sha256=digest(mask),
            meshes=records,
        ),
    )


if __name__ == "__main__":
    folder, path = sys.argv[sys.argv.index("--") + 1 :]
    export(Path(folder).resolve(), Path(path).resolve())
