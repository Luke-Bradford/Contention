"""Replay the sampled hand motion and compare edge stretch with the previous export."""
from pathlib import Path
import json,sys
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from glove_project import BUILD,PREVIOUS,UNIFORMS,TEAMS,digest,read
from sleeve_export import influences,motion
from fabric_skin import pose
import export_kit as kit


def stretch(body,moves):
    names,rot,offset,err,clips=moves
    mesh=body.data
    group=kit.union_groups(mesh)
    joints={body.vertex_groups["index_01_"+side].index for side in ("l","r")}
    keys={group[v.index] for v in mesh.vertices if any(w.group in joints and w.weight>.01 for w in v.groups)}
    if len(keys)!=2:
        raise ValueError(keys)
    ids=[v.index for v in mesh.vertices if group.get(v.index) in keys]
    remap={v:i for i,v in enumerate(ids)}
    points=np.asarray([mesh.vertices[i].co[:] for i in ids])*100@rot+offset
    weights=influences(body,ids,names)
    idx=np.argsort(-weights,axis=1)[:,:4]
    w=np.take_along_axis(weights,idx,axis=1)
    a,b=np.asarray([(remap[i],remap[j]) for e in mesh.edges for i,j in [tuple(e.vertices)] if i in remap]).T
    length=np.linalg.norm(points[a]-points[b],axis=1)
    doc={}
    for name,frames in clips.items():
        over=[]
        for mat in frames:
            current=pose(points,idx,w,mat)
            delta=np.linalg.norm(current[a]-current[b],axis=1)-length
            over.append(np.maximum(0.,delta)*10.)
        v=np.asarray(over)
        time,k=np.unravel_index(v.argmax(),v.shape)
        edge=[ids[a[k]],ids[b[k]]]
        doc[name]=dict(p99=float(np.percentile(v,99)),worst=float(v.max()),frames=len(frames),
                       frame=int(time),edge=edge,rest_mm=float(10.*length[k]),
                       ends_mm=[[round(c*1000.,1) for c in mesh.vertices[i].co] for i in edge])
    return dict(hands=len(ids),edges=len(length),clips=doc)


def main():
    report=read(BUILD/"report.json")
    result={}
    files=[BUILD/"report.json",BUILD/"readback.json",HERE/"sleeve_export.py",HERE/"fabric_skin.py",HERE/"glove_motion.py"]
    for team in TEAMS:
        clips=UNIFORMS/(team+"_poses.json")
        files.append(clips)
        stages={}
        for key,folder in (("before",PREVIOUS),("after",BUILD)):
            src=folder/(team+".blend")
            files.append(src)
            if digest(src)!=report["inputs"][str(src)]:
                raise ValueError(src)
            bpy.ops.wm.open_mainfile(filepath=str(src))
            rig=bpy.data.objects["Rig_"+team+"_0"]
            stages[key]=[]
            for level in range(3):
                body=bpy.data.objects[f"soldier_{team}_0_lod{level}"]
                if level==0:
                    mat=body.matrix_world.inverted()@rig.matrix_world
                    heads={b.name:tuple(100*(mat@b.head_local)) for b in rig.data.bones}
                    moves=motion(read(clips),heads)
                stats=stretch(body,moves)
                if sum(r["frames"] for r in stats["clips"].values())!=855:
                    raise ValueError("Incomplete samples")
                stages[key].append(stats)
                print(team,key,level,stats["hands"],*(round(max(r[k] for r in stats["clips"].values()),4)
                                                     for k in ("p99","worst")),flush=True)
        result[team]=stages
    result["inputs"]={str(p):digest(p) for p in files}
    (BUILD/"strain.json").write_text(json.dumps(result,indent=1))


if __name__=="__main__":
    main()
