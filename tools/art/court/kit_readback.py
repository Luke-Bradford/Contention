"""Check contact in the saved character, then validate all exported skin and rest data."""
import json,sys
from pathlib import Path
from collections import defaultdict
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from export_kit import SOURCE,LOD,BUILD,NAME,FILE,digest,HERE,build,union_groups,skeleton


def contacts(mesh,record):
    parts=union_groups(mesh)
    orig=record["base_vertices"]
    m=build(record["lod"])
    groups=defaultdict(list)
    for f in mesh.polygons:
        i=f.vertices[0]
        groups[parts[i] if i>=orig else -1].append(f.vertices[:])
    trees={}
    for key,faces in groups.items():
        verts=sorted({v for f in faces for v in f})
        ids={v:i for i,v in enumerate(verts)}
        trees[key]=BVHTree.FromPolygons([mesh.vertices[i].co for i in verts],
              [[ids[j] for j in f] for f in faces],all_triangles=True,epsilon=.00007)
    found={-1}
    while True:
        reach={i for i in trees if i not in found and any(trees[k].overlap(trees[i]) for k in found)}
        if not reach:
            break
        if len(found)==1:
            direct=[m.labels[i-orig] for i in reach]
            assert "bag" in direct and direct.count("yoke")==2,direct
        found.update(reach)
    assert len(found)==len(trees),[(i-orig,m.labels[i-orig]) for i in trees if i not in found]
    return len(trees)-1


def read(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False,automatic_bone_orientation=False)
    rig,=[o for o in bpy.context.scene.objects if o.type=="ARMATURE"]
    obj,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    return skeleton(rig),np.asarray(rig.matrix_world),obj


def main():
    path=BUILD/(NAME+".blend")
    bpy.ops.wm.open_mainfile(filepath=str(path))
    record=json.loads((BUILD/"kit.json").read_bytes())
    checked=[]
    for i,lod in enumerate(record["lods"]):
        mesh=bpy.data.objects[LOD[i]].data
        groups=contacts(mesh,lod)
        assert groups>0
        checked.append(groups)
        print("Joined",i,groups,flush=True)
    files=[path,BUILD/"kit.json",FILE,HERE/"export_kit.py",HERE/"kit_cloth.py",HERE/"kit_readback.py"]
    for i,lod in enumerate(record["lods"]):
        source=SOURCE/("soldier_adc_0"+(f"_lod{i}" if i else "")+".fbx")
        original,matrix,_=read(source)
        new=BUILD/lod["fbx"]
        bones,world,ob=read(new)
        assert len(original)==53 and list(bones)==list(original)
        np.testing.assert_allclose(matrix,world,atol=1e-6)
        for name,(parent,*rows) in bones.items():
            assert parent==original[name][0]
            np.testing.assert_allclose(rows,original[name][1:],atol=1.e-5)
        mesh=ob.data
        assert len(mesh.polygons)==lod["triangles"] and len(mesh.vertices)==lod["vertices"]
        assert [slot.name for slot in mesh.materials]==["Kit","Face"]
        assert len(mesh.uv_layers)==2
        for v in mesh.vertices:
            used=[g for g in v.groups if g.weight>.000001]
            assert 1<=len(used)<=4 and abs(sum(g.weight for g in used)-1)<.001
            assert all(ob.vertex_groups[g.group].name in bones for g in used)
        uv=np.empty((len(mesh.loops),2),np.float32)
        mesh.uv_layers[1].data.foreach_get("uv",uv.ravel())
        assert .06<uv.min()<.35 and .52<uv.max()<1
        mesh.uv_layers[0].data.foreach_get("uv",uv.ravel())
        uv[:,1]=1-uv[:,1]
        added=np.asarray([f.loop_indices[:] for f in mesh.polygons
                          if f.vertices[0]>=lod["base_vertices"]])
        assert len(added)==sum(lod["added"].values())
        a=uv[added].astype(np.float16).astype(np.float32)
        assert np.min(np.abs(np.linalg.det(a[:,1:]-a[:,0:1])))>1e-9
        files.extend([new,source])
        print("PASS rig, weights, UVs",i,len(bones),len(mesh.polygons),flush=True)
    report=dict(contacts=checked,inputs={str(p):digest(p) for p in files})
    (BUILD/"readback.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":
    main()
