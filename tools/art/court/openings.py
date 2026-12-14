"""A small, deliberately irregular dry run of both identity channels for Claude."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build

OUT = build.OUT / "Proof"
NAME = "SM_OpeningTest"
IDS = (1, 2, 17, 63, 127, 128, 201, 254, 255)


def check(mesh, records):
    """Check every corner of the exported FBX after importing in a clean scene."""
    assert len(mesh.uv_layers) == 2
    assert len(mesh.color_attributes) == 1
    colours = mesh.color_attributes[0]
    counts = dict.fromkeys(IDS, 0)
    for face in mesh.polygons:
        if mesh.materials[face.material_index].name != "Pane":
            continue
        row = min(records, key=lambda r: sum((v-w)**2 for v, w in zip(face.center, r["centre_m"])))
        for i in face.loop_indices:
            idx = i if colours.domain == "CORNER" else mesh.loops[i].vertex_index
            assert abs(mesh.uv_layers[1].data[i].uv.x - row["u1"]) < .00001
            assert abs(colours.data[idx].color[0] - row["red"]) < .002
        counts[row["id"]] += 1
    assert set(counts.values()) == {6}, counts


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = build.Model()
    m.group = NAME
    m.box("Base", -3.7, 0, 0, 3.7, .21, 7.5)
    records = []
    for k, value in enumerate(IDS):
        i, j = k % 3, k // 3
        x, z = (-2.43, -.16, 2.25)[i], (1.2, 3.53, 6.3)[j] + .11*(i-1)
        w, h = (.67, .48, .91)[i], (.73, .87, .69)[j]
        m.box("Stone", x-w-.09, -.11, z-h-.09, x+w+.09, .01, z+h+.09)
        m.box("Pane", x-w, -.14, z-h, x+w, -.11, z+h)
        records.append(dict(id=value, centre_m=[x, -.125, z], u1=(value+.5)/256, red=value/255))
    obj, = m.objects({s: build.make_material(s) for s in ["Base", "Stone", "Pane"]})
    mesh = obj.data
    uv = mesh.uv_layers.new(name="Opening")
    colour = mesh.color_attributes.new(name="Identity", type="FLOAT_COLOR", domain="CORNER")
    for face in mesh.polygons:
        pane = mesh.materials[face.material_index].name == "Pane"
        row = min(records, key=lambda r: sum((v-w)**2 for v, w in zip(face.center, r["centre_m"])))
        for i in face.loop_indices:
            uv.data[i].uv = (row["u1"] if pane else 0, .5)
            colour.data[i].color = (row["red"] if pane else 0, 0, 0, 1)
    mesh.uv_layers.active_index = 0
    check(mesh, records)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (NAME+".blend")))
    fbx = str(OUT / (NAME+".fbx"))
    bpy.ops.export_scene.fbx(filepath=fbx, mesh_smooth_type="FACE", colors_type="LINEAR",
                             axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_NONE",
                             path_mode="STRIP", bake_anim=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=fbx, import_colors="LINEAR")
    imported, = bpy.context.scene.objects
    check(imported.data, records)
    assert all(abs(a-b) < .0001 for a, b in zip(imported.dimensions, (7.4, .35, 7.5)))
    data = dict(name=NAME, size=[7.4, .35, 7.5], pivot_m=[0, 0, 0], front="-Y", units="metres",
                slots=[mat.name for mat in imported.data.materials], triangles=len(imported.data.loop_triangles),
                decoding="Pane only. floor(UV1.x*256) or round(linear red*255). No lightmap UV generation.",
                windows=records)
    (OUT / (NAME+".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("PASS", NAME, len(records), "openings round trip", data["slots"])


if __name__ == "__main__":
    main()
