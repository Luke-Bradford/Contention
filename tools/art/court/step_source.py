"""Measure the supplied EDP roles against their own retargeted animation clips."""
from pathlib import Path
import sys,json
import numpy as np
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from twill_survey import ART
from sleeve_export import motion,influences
from step_contact import fresh,ROOT,digest,independent,support
from fabric_skin import pose


def read_level(role,lod,doc):
    suffix=f"_lod{lod}" if lod else ""
    file=ART/f"soldier_edp_{role}{suffix}.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(file),use_anim=False)
    mesh,=[v for v in bpy.context.scene.objects if v.type=="MESH"]
    rig=mesh.find_armature()
    M=mesh.matrix_world.inverted()@rig.matrix_world
    # This source stores coordinates in cm. Check head alignment without rescaling.
    heads={b.name:tuple(M@b.head_local) for b in rig.data.bones}
    names,rot,offset,error,clips=motion(doc,heads)
    xyz=np.array([v.co[:] for v in mesh.data.vertices])@rot+offset
    if min(xyz[:,2]) < -5 or not 140<max(xyz[:,2])<220:raise ValueError("Check units")
    feet={}
    for letter in ("l","r"):
        slots={mesh.vertex_groups[x+"_"+letter].index for x in ("foot","ball")}
        ids=[v.index for v in mesh.data.vertices if any(g.group in slots and g.weight>.01 for g in v.groups)]
        if len(ids)<40:raise ValueError("Check foot group")
        rest=xyz[ids]
        weights=influences(mesh,ids,names)
        idx=np.argsort(-weights,axis=1)[:,:4]
        values=np.take_along_axis(weights,idx,axis=1)
        feet[letter]=dict(vertices=len(ids),rest=float(rest[:,2].min()),clips={})
        for key in ("Walk","Run","Kneel"):
            low=[round(float(pose(rest,idx,values,m)[:,2].min()),3) for m in clips[key]]
            feet[letter]["clips"][key]=low
    results={k:support(*(feet[s]["clips"][k] for s in ("l","r"))) for k in ("Walk","Run","Kneel")}
    print(file.name,error,[d["low"] for d in results.values()],flush=True)
    return dict(file=str(file),sha=digest(file),maxHeadErrorCm=error,feet=feet,result=results)


if __name__=="__main__":
    report=dict(script=digest(Path(__file__)),entries={})
    for role in (1,2,3):
        tag=f"edp_{role}"
        doc=fresh(tag)
        rows=[read_level(role,lod,doc) for lod in range(3)]
        report["entries"][tag]=dict(poses=digest(ROOT/(tag+"_poses.json")),levels=rows)
    independent(ROOT/"edp.json",ROOT).write_text(json.dumps(report,indent=1))
