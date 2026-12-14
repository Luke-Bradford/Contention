"""Test both cuffs and the space between each hand and the chest across the six captured clips."""
from pathlib import Path
import sys,json
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cuff_project import TEAMS,UNIFORMS,BUILD,read,digest
from sleeve_export import motion,influences
from drape_motion import exported
from march_export import character,check_clips
from fabric_skin import pose


def wrist(body,clips):
    m=body.data
    rig=body.find_armature()
    rel=body.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(rel@b.head_local)) for b in rig.data.bones}
    names,rot,offset,err,moves=motion(clips,heads)
    uv=m.uv_layers[1].data
    seam=np.array([tuple(f.vertices) for f in m.polygons if .80<uv[f.loop_start].uv.y<.81])
    pts=np.array([v.co[:] for v in m.vertices])
    include=set(seam.flatten())
    hand=np.array([tuple(f.vertices) for f in m.polygons if uv[f.loop_start].uv.y>.83])
    shirt=np.array([tuple(f.vertices) for f in m.polygons if uv[f.loop_start].uv.y<.80
                    and include.intersection(f.vertices[:])])
    # Only the cuff against itself, both gloves, and the attached sleeve row.
    triangles=np.concatenate([seam,hand,shirt])
    use,index=np.unique(triangles,return_inverse=True)
    tri=index.reshape(-1,3)
    sets=list(map(set,tri))
    band=tri[:len(seam)]
    arm=tri[len(seam):]
    rest=pts[use]*100@rot+offset
    weights=influences(body,use.tolist(),names)
    ids=np.argsort(-weights,axis=1)[:,:4]
    skin=np.take_along_axis(weights,ids,axis=1)
    def edges(seg):
        a,b=np.unique(np.sort(np.stack((seg,np.roll(seg,-1,axis=1)),axis=-1).reshape(-1,2),axis=1),axis=0).T
        return a,b,np.linalg.norm(rest[a]-rest[b],axis=1)
    links=[edges(band),edges(arm[:len(hand)])]
    results={}
    for clip,frames in moves.items():
        row=dict(frames=len(frames),self_hit=0,arm_hit=0,mm=0.,glove_mm=0.)
        for mat in frames:
            points=pose(rest,ids,skin,mat)
            values=points.tolist()
            t=BVHTree.FromPolygons(values,band,all_triangles=True)
            u=BVHTree.FromPolygons(values,arm,all_triangles=True)
            if any(sets[a].isdisjoint(sets[b]) for a,b in t.overlap(t)):
                row["self_hit"]+=1
            if any(sets[a].isdisjoint(sets[b+len(band)]) for a,b in t.overlap(u)):
                row["arm_hit"]+=1
            for key,(a,b,l) in zip(("mm","glove_mm"),links):
                over=np.linalg.norm(points[a]-points[b],axis=1)-l
                row[key]=max(row[key],float(over.max()*10.))
        results[clip]=row
    return results


def run():
    rows={}
    files=[Path(__file__).resolve(),BUILD/"report.json",BUILD/"readback.json",
           *[HERE/p for p in ("drape_motion.py","march_export.py","fabric_skin.py","sleeve_export.py")]]
    for team in TEAMS:
        sample=UNIFORMS/(team+"_poses.json")
        body=BUILD/(team+".blend")
        paths=[BUILD/f"soldier_{team}_0_lod{i}.fbx" for i in range(3)]
        files.extend([body,sample,*paths])
        pockets=[exported(path,team,i) for i,path in enumerate(paths[:2])]
        bpy.ops.wm.open_mainfile(filepath=str(body))
        rows[team]=[]
        poses=read(sample)
        for i in range(3):
            row=wrist(bpy.data.objects[f"soldier_{team}_0_lod{i}"],poses)
            print(team,i,"hits and edge growth",
                  *(sum(v[k] for v in row.values()) for k in ("self_hit","arm_hit")),
                  *(round(max(v[k] for v in row.values()),3) for k in ("mm","glove_mm")),flush=True)
            stats=dict(wrists=row)
            if i<2:
                data=character(team,i,poses)
                stats.update(check_clips(data,{"pockets":pockets[i]}))
                print(team,i,"pockets",sum(v["contact"] for v in stats["pockets"].values()),flush=True)
            rows[team].append(stats)
    rows["inputs"]={str(p):digest(p) for p in files}
    (BUILD/"motion.json").write_text(json.dumps(rows,indent=1))


if __name__=="__main__":
    run()
