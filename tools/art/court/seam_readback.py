"""Reopen the six private character meshes. Compare their actual bone transforms with the original FBX files."""
import json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sleeve_project import SOURCE
from seam_project import TEAMS,BUILD,read,digest
from kit_readback import read as fbx


def main():
    doc=read(BUILD/"report.json")
    files=[HERE/"kit_readback.py",Path(__file__).resolve(),BUILD/"report.json"]
    for k,v in doc["inputs"].items():
        if digest(Path(k))!=v:
            raise ValueError(k)
    for team in TEAMS:
        for i,lod in enumerate(doc[team]["lods"]):
            source=SOURCE/(f"soldier_{team}_0"+(f"_lod{i}" if i else "")+".fbx")
            original,matrix,_=fbx(source)
            new=BUILD/lod["fbx"]
            bones,world,ob=fbx(new)
            assert len(original)==53 and list(bones)==list(original)
            np.testing.assert_allclose(matrix,world,atol=1.e-6)
            for name,(parent,*rows) in bones.items():
                assert parent==original[name][0]
                np.testing.assert_allclose(rows,original[name][1:],atol=1.e-5)
            mesh=ob.data
            assert len(mesh.polygons)==lod["triangles"] and len(mesh.vertices)==lod["vertices"]
            assert [slot.name for slot in mesh.materials]==["Kit","Face"] and len(mesh.uv_layers)==2
            for v in mesh.vertices:
                used=[g for g in v.groups if g.weight>.000001]
                assert 1<=len(used)<=4 and abs(sum(g.weight for g in used)-1)<.001
                assert all(ob.vertex_groups[g.group].name in bones for g in used)
            uv=np.empty((len(mesh.loops),2),np.float32)
            mesh.uv_layers[1].data.foreach_get("uv",uv.ravel())
            assert np.isfinite(uv).all() and 0<=uv.min() and uv.max()<=1
            mesh.uv_layers[0].data.foreach_get("uv",uv.ravel())
            for raw in (uv,np.abs(uv-[0.,1.])):
                a=raw.reshape(-1,3,2).astype(np.float16).astype(float)
                assert np.min(np.abs(np.linalg.det(a[:,1:]-a[:,0:1])))>1.e-9
            if i<2:
                assert lod["collar"]==(924 if i==0 else 216)
                for stage in ("before","after"):
                    assert sum(r["frames"] for r in lod[stage].values())==855
                    assert bool(sum(r["hits"] for r in lod[stage].values()))==(stage=="before")
            for clips in lod["clearance"].values():
                assert sum(v["frames"] for v in clips.values())==855
                assert not any(v["contact"] for v in clips.values())
            files.extend([source,new])
            print("PASS",team,i,len(bones),len(mesh.polygons))
    (BUILD/"readback.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


main()
