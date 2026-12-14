"""Independently read each static layer back from the game FBX handoff."""
import json
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fog


def verify():
    study=json.loads((fog.OUT/"study.json").read_text())
    assert not study["blockout"]
    assert set(study["assets"])==set(fog.PARTS)
    for key,spec in study["assets"].items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path=fog.OUT/(spec["name"]+".fbx")
        bpy.ops.wm.fbx_import(filepath=str(path),import_colors="LINEAR")
        obj,=bpy.context.scene.objects
        mesh=obj.data
        assert obj.location.length<.0001,key
        assert max(abs(a-b) for a,b in zip(obj.dimensions,spec["size"]))<.0005,key
        assert len(mesh.loop_triangles)==spec["triangles"],key
        assert [m.name for m in mesh.materials]==spec["slots"],key
        assert [layer.name for layer in mesh.uv_layers]==["Metres"],key
        assert all(m.name in study["surfaces"] for m in mesh.materials)
        if key=="column":
            people=fog.PLAN[key]["people"]
            for x,y in people:
                heights=[v.co.z for v in mesh.vertices if abs(v.co.x-x)<.58 and abs(v.co.y-y)<.73]
                assert 1.52<max(heights)<2 and abs(min(heights))<.002,(x,y)
        print("PASS",key,len(mesh.loop_triangles),"triangles",len(mesh.materials),"slots")
    print("PASS",len(study["assets"]),"metric layers")


if __name__=="__main__":
    verify()
