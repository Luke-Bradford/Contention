"""Check the entire original pack, including trim, against the belt in recorded poses."""
from pathlib import Path
import sys,json
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fabric_pack import fitted,SPINE
from fabric_motion import geometry,matrix,alignment,WORK,digest,read,recordings,measure
from fabric_source import save_source

RISE=3.5


def local_motion(doc,heads):
    names=list(doc["skeleton"])
    ref=matrix(list(doc["skeleton"].values()))
    axes,origin,_=alignment(list(heads.values()),ref[[names.index(k) for k in heads],:3,3])
    idx=[names.index(j) for j in ("pelvis",SPINE)]
    inv=np.linalg.inv(ref[idx])
    motions={}
    for name,clip in doc["clips"].items():
        poses=[]
        for frame in clip["frames"]:
            belt,pack=matrix([frame[j] for j in idx])@inv
            # Express both in pack space. Only the belt then moves.
            poses.append(np.linalg.solve(pack,belt))
        motions[name]=np.asarray(poses)
    return axes,origin,motions


def subset(m,points,joint):
    faces=[ids for ids,_,_ in m.faces if m.bones[ids[0]]==joint]
    used,local=np.unique(np.asarray(faces),return_inverse=True)
    if any(m.bones[i]!=joint for i in used):
        raise ValueError("Panel crosses two joints")
    return points[used],local.reshape(-1,3).tolist()


def sweep(level,rise,axes,origin,motions):
    m=fitted(level,rise)
    pts=np.asarray(m.points)*.1@axes+origin
    bag,bf=subset(m,pts,SPINE)
    pocket,pf=subset(m,pts,"pelvis")
    fixed=BVHTree.FromPolygons(bag.tolist(),bf,all_triangles=True)
    bottom=bag[:,2].min()
    result={}
    for clip,sequence in motions.items():
        moving=pocket@np.swapaxes(sequence[:,:3,:3],1,2)+sequence[:,None,:3,3]
        result[clip]=sum(bool(fixed.overlap(BVHTree.FromPolygons(p.tolist(),pf,all_triangles=True)))
                         for p in moving if p[:,2].max()>=bottom)
    return result


def main():
    doc=recordings()
    baseline=read(WORK/"contact.json")
    for name,sha in baseline["inputs"].items():
        if digest(Path(name))!=sha:
            raise ValueError("Rerun fabric_motion.py for "+name)
    _,heads,_,_=geometry()
    motion=local_motion(doc,heads)
    runs={str(level):{str(i*.5):sweep(level,i*.5,*motion) for i in range(13)} for level in (0,1)}
    for level,samples in runs.items():
        first=min(float(k) for k,row in samples.items() if not any(row.values()))
        print("First clear lift in cm",level,first,flush=True)
        if first>RISE-.5 or any(samples[str(RISE)].values()):
            raise ValueError("Recheck lift for LOD "+level)
    for name,clip in baseline["clips"].items():
        if runs["0"]["0.0"][name]!=clip["stats"]["pockets_bag"]["touch"]:
            raise ValueError("Check transforms for "+name)
    connections=save_source(RISE)
    trial=measure(RISE)
    for name,clip in trial.items():
        if clip["samples"]!=baseline["clips"][name]["samples"]:
            raise ValueError(name)
        for test in ("sleeves_bag","sleeves_pockets","torso_tabs","torso_back","upper_lid","pockets_bag"):
            if clip["stats"][test]["touch"]:
                raise ValueError((name,test))
    files=[WORK/k for k in ("contact.json","fitted_contact.json","FittedLoad.blend")]
    files.extend(HERE/k for k in ("fabric_clearance.py","fabric_source.py","fabric_pack.py"))
    report=dict(runs=runs,rise_cm=RISE,attached_parts=connections,inputs={str(p):digest(p) for p in files})
    (WORK/"sweep.json").write_text(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
