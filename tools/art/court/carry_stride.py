"""Check the weight-bearing feet in the six poses against the nominal level surface."""
from pathlib import Path
import sys,json
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from carry_project import WORK,BUILD,UNIFORMS,TEAMS,read,digest
from export_kit import union_groups
from sleeve_export import motion,influences
from fabric_skin import pose
from march_export import tree


def walk(team,people,doc):
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(team+".blend")))
    man=bpy.data.objects[f"soldier_{team}_0_lod0"]
    rig=man.find_armature()
    M=man.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
    names,rot,offset,residual,clips=motion(doc,heads)
    print("Rest transform",team,rot.round(4),offset.round(3))
    mesh=man.data
    xyz=np.array([tuple(v.co) for v in mesh.vertices])*100.
    parts=union_groups(mesh)
    labels=np.array([parts[i] for i in range(len(xyz))])
    trousers=[]
    shoes=[]
    soles=[]
    bands=[]
    for r in np.unique(labels[xyz[:,2]<50.]):
        coords=xyz[labels==r]
        lo,hi=coords.min(0),coords.max(0)
        if hi[2]>88. and lo[2]<10.: trousers.append(r)
        if hi[2]<11. and lo[2]<-1.: shoes.append(r)
        if hi[2]<5. and lo[2]<1. and hi[1]-lo[1]>26.: soles.append(r)
        if 37.<lo[2]<45. and hi[2]<47. and hi[1]-lo[1]>13.: bands.append(r)
    if list(map(len,[trousers,shoes,soles,bands]))!=[1,2,2,4]:
        raise ValueError((trousers,shoes,soles,bands))
    faces=np.array([tuple(f.vertices) for f in mesh.polygons])
    selected=np.isin(labels,shoes+soles+trousers+bands)
    low=np.flatnonzero(selected)
    remap=np.full(len(xyz),-1)
    remap[low]=np.arange(len(low))
    indices={r:remap[faces[labels[faces[:,0]]==r]] for r in trousers+bands}
    feet=xyz[low]@rot+offset
    w=influences(man,low,names)
    idx=np.argsort(-w,axis=1)[:,:4]
    weights=np.take_along_axis(w,idx,axis=1)
    walk=clips["Walk"]
    def inspect(pts):
        def heights(group):
            mask=np.isin(labels[low],group)
            return [round(float(pts[mask&(feet[:,0]*s>0),2].min()),2) for s in (-1,1)]
        cloth=tree(pts,indices[trousers[0]])
        hits=[len(tree(pts,indices[r]).overlap(cloth)) for r in bands]
        return dict(upper_cm=heights(shoes),sole_cm=heights(soles),band_crossings=hits)
    bind=inspect(feet)
    steps=[inspect(pose(feet,idx,weights,f)) for f in walk]
    print(team,"rest",bind)
    for key in ("upper_cm","sole_cm","band_crossings"):
        b=np.asarray([s[key] for s in steps])
        print(key,"range",b.min(),b.max(),"support minimum",b.min(1).min(),b.min(1).max())
    lineup={}
    for actor in people:
        if actor["person"]["team"]!=team:continue
        ref=actor["ref"]
        t=ref["phase"]*len(walk)
        j=int(t)
        key=actor["person"]["id"]
        lineup[key]=dict(frame=t,base_cm=ref["pose"][2],samples=steps[j:j+2])
        print(key,lineup[key])
    return dict(bind=bind,walk=steps,cast=lineup)


if __name__=="__main__":
    ref=WORK/"Individual/fit.json"
    deps=[ref,Path(__file__).resolve(),HERE/"fabric_skin.py",HERE/"sleeve_export.py",HERE/"march_export.py",HERE/"export_kit.py"]
    results={}
    for t in TEAMS:
        src=UNIFORMS/(t+"_poses.json")
        deps.extend([src,BUILD/(t+".blend")])
        results[t]=walk(t,read(ref)["actors"],read(src))
    results["inputs"]={str(k):digest(k) for k in deps}
    (BUILD/"stride.json").write_text(json.dumps(results,indent=1))
