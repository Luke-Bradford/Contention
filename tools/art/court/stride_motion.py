"""Replay both boots at each detail level. Heights are relative to the actor origin."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stride_project import BUILD,UNIFORMS,TEAMS,read,digest
from stride_boot import build
from sleeve_export import motion,influences
from fabric_skin import pose
from march_export import tree


def foot(man,names,rot,offset,clips,ids,team,level,letter):
    model=build(team,1 if letter=="l" else -1,level)
    face=np.array([f for f,uv,s in model.faces])
    kinds=np.asarray(model.materials)
    bottom=face[np.isin(kinds,["outsole","tread"])]
    upper=face[np.isin(kinds,["leather","collar","lace"])]
    xyz=np.array([tuple(man.data.vertices[v].co) for v in ids])*100
    rest=xyz@rot+offset
    w=influences(man,ids,names)
    idx=np.argsort(-w,axis=1)[:,:3]
    weights=np.take_along_axis(w,idx,axis=1)
    soles=np.unique(bottom)
    upper_ids=np.unique(upper)
    edge=np.unique(np.sort(np.vstack([face[:,[0,1]],face[:,[1,2]],face[:,[2,0]]]),axis=1),axis=0)
    a,b=edge.T
    def lengths(p):return np.linalg.norm(p[a]-p[b],axis=1)
    bind=lengths(rest)
    if bind.min()<=.00001:
        raise ValueError("Collapsed edge")
    results={}
    for key,frames in clips.items():
        growth=0.
        cross=[]
        heights=[]
        for j,frame in enumerate(frames):
            pts=pose(rest,idx,weights,frame)
            stretch=lengths(pts)-bind
            growth=max(growth,float(stretch.max()*10.))
            if tree(pts,upper).overlap(tree(pts,bottom)):
                cross.append(j)
            if key=="Walk":
                heights.append(round(float(pts[soles,2].min()),3))
        stats=dict(frames=len(frames),cross=cross,growth_mm=growth)
        if heights:stats["walk_cm"]=heights
        if cross:print(team,level,letter,key,"crossings",len(cross),flush=True)
        results[key]=stats
    report=dict(rest_mm=float(rest[soles,2].min()*10.),upper_mm=float(rest[upper_ids,2].min()*10.),clips=results)
    print(team,level,letter,"toe to sole",round(report["upper_mm"],2),"growth mm",
          round(max(v["growth_mm"] for v in results.values()),1),flush=True)
    return report


def simulate():
    files=[Path(__file__).resolve(),BUILD/"readback.json",BUILD/"report.json",
           HERE/"march_export.py",HERE/"fabric_skin.py",HERE/"sleeve_export.py"]
    data=read(BUILD/"report.json")
    report={}
    for team in TEAMS:
        source=BUILD/(team+".blend")
        samples=UNIFORMS/(team+"_poses.json")
        files.extend([source,samples])
        bpy.ops.wm.open_mainfile(filepath=str(source))
        doc=read(samples)
        report[team]=[]
        for i,row in enumerate(data[team]["lods"]):
            man=bpy.data.objects[f"soldier_{team}_0_lod{i}"]
            rig=man.find_armature()
            M=man.matrix_world.inverted()@rig.matrix_world
            heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
            names,rot,offset,err,clips=motion(doc,heads)
            stats={s:foot(man,names,rot,offset,clips,ids,team,i,s) for s,ids in row["boots"].items()}
            steps=np.min([s["clips"]["Walk"]["walk_cm"] for s in stats.values()],axis=0)
            print("Support",team,i,steps.min(),steps.max(),flush=True)
            report[team].append(stats)
    report["inputs"]={str(p):digest(p) for p in files}
    (BUILD/"motion.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":simulate()
