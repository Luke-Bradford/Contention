"""Check links from the tread and lacing to the moving upper and from the upper to the trousers."""
from pathlib import Path
import sys,json
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bend_project import read,BUILD,UNIFORMS,TEAMS,digest
from sleeve_export import motion,influences
from fabric_skin import pose
from export_kit import union_groups
from march_export import tree


def pad(man,row,samples,team,level):
    from bend_pad import build
    m=man.data
    rig=man.find_armature()
    M=man.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
    names,rot,offset,_,clips=motion(samples,heads)
    parts=union_groups(m)
    pants=parts[row["lower"][0]]
    cloth=[i for i,k in parts.items() if k==pants and .18<m.vertices[i].co.z<.84]
    results={}
    for s,side in (("l",1),("r",-1)):
        model=build(team,side,level)
        panels=np.array([f for f,_,_ in model.faces])
        face=np.isin(model.materials,["rim","cap"])
        chosen=row["pads"][s]+[i for i in cloth if m.vertices[i].co.x*side>0]
        ids=np.full(len(m.vertices),-1)
        ids[chosen]=np.arange(len(chosen))
        faces=ids[np.array([f.vertices[:] for f in m.polygons])]
        trousers=faces[(faces>=len(model.points)).all(axis=1)]
        if not len(trousers):raise ValueError("Missing cloth")
        rest=np.array([m.vertices[j].co[:] for j in chosen])*100@rot+offset
        w=influences(man,chosen,names)
        idx=np.argsort(-w,axis=1)[:,:4]
        weights=np.take_along_axis(w,idx,axis=1)
        summary={}
        for key,frames in clips.items():
            open_pad=[]
            through=[]
            height=[]
            for j,f in enumerate(frames):
                pts=pose(rest,idx,weights,f)
                overlap=tree(pts,panels).overlap(tree(pts,trousers))
                if not overlap:open_pad.append(j)
                seen={model.materials[a] for a,b in overlap if face[a]}
                if seen:through.append((j,sorted(seen)))
                if key=="Kneel":height.append(float(pts[:len(model.points),2].min()))
            record=dict(frames=len(frames),open=open_pad,through=through)
            if height:record.update(low_cm=min(height),high_cm=max(height),sample_cm=height[199])
            summary[key]=record
            if open_pad or through:print(team,level,s,key,len(open_pad),len(through),through[:1],flush=True)
        print("Kneel",team,level,s,summary["Kneel"]["sample_cm"],flush=True)
        results[s]=summary
    return results


def contact(man,row,samples):
    m=man.data
    rig=man.find_armature()
    M=man.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
    names,rot,offset,_,clips=motion(samples,heads)
    parts=union_groups(m)
    chosen=row["lower"]+row["boots"]["l"]+row["boots"]["r"]
    ids=np.full(len(m.vertices),-1)
    ids[chosen]=np.arange(len(chosen))
    faces=ids[np.array([f.vertices[:] for f in m.polygons])]
    faces=faces[(faces>=0).all(1)]
    rest=np.array([m.vertices[j].co[:] for j in chosen])*100@rot+offset
    w=influences(man,chosen,names)
    idx=np.argsort(-w,axis=1)[:,:4]
    weights=np.take_along_axis(w,idx,axis=1)
    result={}
    for side in ("l","r"):
        sign=1 if side=="l" else -1
        tris=faces[(rest[faces,0]*sign>0).all(axis=1)]
        tag=np.array([parts[chosen[j]] for j in tris[:,0]])
        root=parts[row["boots"][side][0]]
        pants=parts[row["lower"][0]]
        other=set(tag)-{root,pants}
        shell=tris[tag==root]
        cloth=tris[tag==pants]
        trims=tris[(tag!=root)&(tag!=pants)]
        lookup=tag[(tag!=root)&(tag!=pants)]
        assert len(shell) and len(cloth)
        summary={}
        for key,frames in clips.items():
            torn=[]
            separated=[]
            for j,f in enumerate(frames):
                pts=pose(rest,idx,weights,f)
                core=tree(pts,shell)
                if not core.overlap(tree(pts,cloth)):
                    separated.append(j)
                if not len(trims):continue
                extra=tree(pts,trims)
                touched={lookup[a] for a,b in extra.overlap(core)}
                if touched!=other:
                    pairs={(lookup[a],lookup[b]) for a,b in extra.overlap(extra) if lookup[a]!=lookup[b]}
                    previous=set()
                    while previous!=touched:
                        previous=touched.copy()
                        touched.update(a for a,b in pairs if b in previous)
                    if touched!=other:
                        torn.append((j,sorted(map(int,other-touched))))
            summary[key]=dict(frames=len(frames),floating=torn,open=separated)
            if torn or separated:print(side,key,len(torn),torn[:2],len(separated),flush=True)
        result[side]=dict(extras=len(other),clips=summary)
    return result


if __name__=="__main__":
    report=read(BUILD/"report.json")
    files=[Path(__file__).resolve(),BUILD/"report.json",HERE/"march_export.py",HERE/"fabric_skin.py",
           HERE/"sleeve_export.py",HERE/"bend_pad.py",HERE/"export_kit.py"]
    results={"pads":{}}
    for t in TEAMS:
        model=BUILD/(t+".blend")
        sample=UNIFORMS/(t+"_poses.json")
        files.extend([model,sample])
        bpy.ops.wm.open_mainfile(filepath=str(model))
        rows=[]
        results["pads"][t]=[]
        for level,row in enumerate(report[t]["lods"]):
            print(t,level,flush=True)
            results["pads"][t].append(pad(bpy.data.objects[f"soldier_{t}_0_lod{level}"],row,read(sample),t,level))
            rows.append(contact(bpy.data.objects[f"soldier_{t}_0_lod{level}"],row,read(sample)))
        results[t]=rows
    results["inputs"]={str(p):digest(p) for p in files}
    (BUILD/"contact.json").write_text(json.dumps(results,indent=1))
