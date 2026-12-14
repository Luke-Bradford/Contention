"""Read the handoff from disk in Blender and check the actual FBXs and editable files."""
import json
from pathlib import Path

import bpy

OUT = Path(__file__).resolve().parents[3] / "Saved/Court/Proof"


def check(file):
    spec = json.loads(file.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(file.with_suffix(".fbx")),import_colors="LINEAR")
    obj, = bpy.context.scene.objects
    mesh = obj.data
    assert obj.location.length < .0001
    assert all(abs(x-y)<.0005 for x,y in zip(obj.dimensions,spec["size"])),obj.dimensions
    assert [s.name for s in mesh.materials] == spec["slots"]
    assert len(mesh.loop_triangles) == spec["triangles"]
    assert mesh.uv_layers
    if "openings" in spec:
        assert len(mesh.uv_layers)==2
        ids = set()
        for face in mesh.polygons:
            if mesh.materials[face.material_index].name!="Pane":
                continue
            value, = {int(mesh.uv_layers[1].data[i].uv.x*256) for i in face.loop_indices}
            ids.add(value)
        assert sorted(ids)==spec["openings"]
    # The FBX is geometry only. Blender's preview textures live in the source.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(file.with_suffix(".blend"))) as (src,dst):
        assert src.objects
        dst.objects = list(src.objects)
    assert all(o for o in dst.objects)
    for img in bpy.data.images:
        if img.users and img.source=="FILE" and not img.packed_file:
            assert Path(bpy.path.abspath(img.filepath)).is_file(),img.filepath
    print("PASS",spec["name"],spec["triangles"],flush=True)


files = sorted(OUT.glob("SM_*.json"))
assert len(files)==9
for file in files:
    check(file)
