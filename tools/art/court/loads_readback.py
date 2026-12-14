"""Independent FBX and material data check, including unchanged body weights."""
import sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kit_readback import read as fbx
from loads_project import BUILD,SCRIPTS,kit,read,digest


def skin(obj):
    rows=[]
    for v in obj.data.vertices:
        w={obj.vertex_groups[g.group].name:round(g.weight,5) for g in v.groups if g.weight>1.e-6}
        assert 1<=len(w)<=4 and abs(sum(w.values())-1)<.001
        rows.append((tuple(round(x,4) for x in v.co),w))
    return rows


def layer(mesh,i):
    uv=np.empty((len(mesh.loops),2),np.float32)
    mesh.uv_layers[i].data.foreach_get("uv",uv.ravel())
    uv[:,1]=1-uv[:,1]
    assert np.isfinite(uv).all()
    return uv


def verify():
    report=read(BUILD/"rigged.json")
    inputs=report["inputs"]
    for path,sha in inputs.items():
        assert digest(Path(path))==sha,path
    for idx,ref in enumerate(read(kit.BUILD/"kit.json")["lods"]):
        path=kit.BUILD/ref["fbx"]
        inputs[str(path)]=digest(path)
        orig,world,ob=fbx(path)
        assert len(orig)==53
        weights=skin(ob)[:ref["base_vertices"]]
        for key,records in report["meshes"].items():
            row=records[idx]
            bones,matrix,model=fbx(BUILD/row["fbx"])
            assert list(bones)==list(orig)
            for name,(parent,*transforms) in bones.items():
                assert parent==orig[name][0]
                np.testing.assert_allclose(transforms,orig[name][1:],atol=1.e-5,rtol=0)
            np.testing.assert_allclose(world,matrix,atol=1.e-6)
            mesh=model.data
            assert len(mesh.vertices)==row["vertices"] and len(mesh.polygons)==row["triangles"]
            assert [m.name for m in mesh.materials]==["Kit","Face"]
            assert len(mesh.uv_layers)==3
            current=skin(model)
            assert current[:len(weights)]==weights
            assert all(list(w) in [["spine_03"],["pelvis"]] for _,w in current[len(weights):])
            assert all(len(f.vertices)==3 for f in mesh.polygons)
            new=np.asarray([f.loop_indices[:] for f in mesh.polygons if f.vertices[0]>=row["base_vertices"]])
            assert len(new)==sum(row["added"].values())
            sheet=layer(mesh,2)
            assert sheet[:,0].min()>=0 and sheet[:,0].max()>.94 and sheet.max()<1
            assert .07<layer(mesh,1)[:,0].min()<.3
            for i in (0,2):
                uv=layer(mesh,i)[new].astype(np.float16).astype(np.float32)
                if i==2:
                    uv=uv[uv[:,:,0].min(axis=1)>.05]
                    assert len(uv)>15
                assert np.min(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])))>1.e-9
            print("PASS",key,idx,"unchanged skin and aligned UVs",len(weights),flush=True)
    for p in [SCRIPTS/"loads_readback.py",BUILD/"rigged.json",SCRIPTS/"kit_readback.py"]:
        inputs[str(p)]=digest(p)
    (BUILD/"verified.json").write_text(json.dumps(inputs,indent=1))


if __name__=="__main__":
    verify()
