"""Private Blender check of the actual loop sheets against the two fixed views.

Draw the room planes behind the surviving wall. Compare at the same beat
as the gas render. The roof plane follows the camera, the room planes do not.
"""

import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_clock import COUNT, HERE
from house_sheets import FRAMES, OVERLAP
from house_stage import assemble
from house_verify import release
from house_cards import sheets_hash


def plane(sc, root, rec, frame, outline):
    name = rec["name"]
    plume = name == "roof_plume"
    up = Vector(rec["up"])
    right = Vector(rec["right"])
    P = sc.objects["west_6"].location + Vector(rec["pivot_m"])
    if plume:
        basis = sc.camera.matrix_world.to_3x3()
        right, up = basis.col[0], basis.col[1]
    span = rec["span_m"]
    x0, y0 = rec["pivot_uv"]
    square = [
        P + span * ((x - x0) * right + (y0 - y) * up)
        for x, y in [(0, 1), (1, 1), (1, 0), (0, 0)]
    ]
    corners = [(x / 256, y / 256) for x, y in reversed(outline)]
    positions = [P + span * ((x - x0) * right + (y0 - y) * up) for x, y in corners]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(positions, [], [tuple(range(len(corners)))])
    uv = mesh.uv_layers.new(name="Atlas")
    row, col = divmod(frame, 8)
    for i, (x, y) in enumerate(corners):
        uv.data[i].uv = ((col + x) / 8, 1 - (row + y) / 8)
    obj = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(obj)
    obj.visible_camera = True
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mesh.materials.append(mat)
    tree = mat.node_tree
    link = tree.links.new
    new = tree.nodes.new
    img = new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(root / rec["texture"]))
    img.image.alpha_mode = "CHANNEL_PACKED"
    img.image.colorspace_settings.name = "sRGB" if plume else "Non-Color"
    img.interpolation = "Linear"
    weighting = new("ShaderNodeMath")
    weighting.operation = "MULTIPLY"
    top = name == "room_overhead"
    weighting.inputs[1].default_value = 0.93 if plume else (0.64 if top else 0.87)
    link(img.outputs["Alpha"], weighting.inputs[0])
    mix = new("ShaderNodeMixShader")
    emit = new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 0.39 if plume else (1.92 if top else 2.83)
    link(img.outputs["Color"], emit.inputs["Color"])
    link(weighting.outputs[0], mix.inputs[0])
    link(new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    link(emit.outputs[0], mix.inputs[2])
    link(mix.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    return square, positions


def area(sc, positions):
    coords = [world_to_camera_view(sc, sc.camera, p) for p in positions]
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(coords, coords[1:] + coords[:1]))
    return abs(area) * 0.5


def study(root, dest, height, f):
    if height not in (40, 150) or not COUNT - FRAMES <= f < COUNT - OVERLAP:
        raise ValueError("Choose an unblended frame at game height")
    folder = root / "HouseFire"
    release(folder)
    dest.mkdir(exist_ok=False)
    sc, pose = assemble(root, height, 8)
    pose(f)
    sc.view_layers[0].update()
    for obj in sc.objects:
        if obj.type == "VOLUME" and obj.data.name in ("Room", "Plume"):
            obj.hide_render = True
    if any(o.type == "VOLUME" and not o.hide_render for o in sc.objects):
        raise ValueError("Unexpected volume")
    sheets = json.loads((HERE / "house_sheets.json").read_bytes())
    contours = json.loads((HERE / "house_cards.json").read_bytes())
    if contours["source"] != sheets_hash():
        raise ValueError("Stale sheet trim")
    budget = {}
    for r in sheets:
        polygons = plane(
            sc,
            folder / "Sheets",
            r,
            f - (COUNT - FRAMES),
            contours["corners_px"][r["name"]],
        )
        budget[r["name"]] = [round(area(sc, xyz) * 1280 * 720) for xyz in polygons]
    print("Projected areas before depth, clipping and opacity", budget, flush=True)
    (dest / "areas.json").write_text(json.dumps(budget), encoding="utf8")
    sc.render.filepath = str(dest / "proxy.png")
    bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    folder, dest, height, f = sys.argv[sys.argv.index("--") + 1 :]
    study(Path(folder).resolve(), Path(dest).resolve(), int(height), int(f))
