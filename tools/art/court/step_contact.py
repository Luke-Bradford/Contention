"""Reconstruct the minimum boot height in actor space from two distinct art sources."""
from pathlib import Path
import argparse,json
import numpy as np
import wardrobe_project as wardrobe
from step_project import HERE,ROOT,TRIAL,SOURCE,read,digest,independent,verify,TAGS
from fabric_skin import matrix,pose

ORIGINAL=wardrobe.body.UNIFORMS
BOOTS=("Moving","Fitted")
STANDING=("Idle","Walk","Run","Kneel","CrouchWalk","TurnLeft","TurnRight","Dive")


def posed(doc):
    names=list(doc["skeleton"])
    bind=matrix(list(doc["skeleton"].values()))
    inverse=np.linalg.inv(bind)
    return names,{key:np.array([matrix(f)@inverse for f in clip["frames"]])
                  for key,clip in doc["clips"].items() if key in STANDING}


def support(left,right):
    a,b=np.asarray(left),np.asarray(right)
    if a.ndim!=1 or a.shape!=b.shape or not a.size or not np.isfinite([a,b]).all():
        raise ValueError("No paired frames")
    z=np.minimum(a,b)
    return dict(low=round(float(z.min()),3),high=round(float(z.max()),3),
                worst=int(z.argmin()),below=int((z < -1.).sum()),frames=len(z))


def check_sources():
    for p,sha in read(ROOT/"soles.json").items():
        if digest(Path(p))!=sha:raise ValueError("Changed source "+p)
    report=read(wardrobe.WORK/"bindings.json")
    if report["inputs"]!=wardrobe.inputs():raise ValueError("Changed wardrobe")
    for k in wardrobe.body.MESH.values():
        if digest(SOURCE/k)!=report["files"][k] or digest(TRIAL/k)!=digest(SOURCE/k):
            raise ValueError("Wrong role-zero body")
    for team in ("adc","edp"):
        doc=read(ORIGINAL/(team+"_poses.json"))
        for path,sha in doc["inputs"].items():
            if "Anims_" in path and digest(SOURCE/f"Content/Units/Soldiers/Anims_{team}_0"/Path(path).name)!=sha:
                raise ValueError("Mismatched original animation")
    return digest(ROOT/"soles.json")


def fresh(tag):
    p=ROOT/(tag+"_poses.json")
    if digest(p)!=(ROOT/(tag+"_poses.sha256")).read_text(encoding="utf-8-sig").lower().strip():
        raise ValueError("New poses changed")
    doc=read(p)
    paths=doc["inputs"]
    if len(paths)!=13 or any(digest(Path(f))!=v for f,v in paths.items()):raise ValueError(tag)
    if str(TRIAL/f"Content/Units/Soldiers/SK_Soldier_{tag}.uasset") not in paths:
        raise ValueError("Unexpected body")
    return doc


def evaluate(src,arrays):
    names,clips=posed(src)
    if list(arrays["names"])!=names:raise ValueError("Skeleton order")
    results={}
    for key,frames in clips.items():
        levels=[]
        for level in range(3):
            h=[]
            for side in ("l","r"):
                prefix=f"{level}_{side}_"
                rest,idx,w=[arrays[prefix+field] for field in ("rest","bones","weights")]
                h.append([round(float(pose(rest,idx,w,f)[:,2].min()),3) for f in frames])
            levels.append(dict(support=support(*h),left=h[0],right=h[1]))
        results[key]=levels
    return results


def compare(old,new):
    if list(old["skeleton"])!=list(new["skeleton"]):raise ValueError("Skeleton changed")
    np.testing.assert_allclose(list(old["skeleton"].values()),list(new["skeleton"].values()),atol=.0001,rtol=0)
    result={}
    for key,prior in old["clips"].items():
        later=new["clips"][key]
        a,b=[np.array(d["frames"]) for d in (prior,later)]
        if a.shape!=b.shape or abs(prior["duration"]-later["duration"])>.0001:
            result[key]=dict(resampled=True)
            continue
        delta=np.linalg.norm(a[:,:,:3]-b[:,:,:3],axis=2)
        # Unit quaternions q and -q represent the same rotation.
        plus,minus=[np.linalg.norm(a[:,:,3:7]+sign*b[:,:,3:7],axis=2) for sign in (1,-1)]
        result[key]=dict(resampled=False,maxCm=float(delta.max()),maxQuat=float(np.minimum(plus,minus).max()),
                         maxScale=float(abs(a[:,:,7:]-b[:,:,7:]).max()))
    return result


def run(earlier=False):
    report=dict(sources=check_sources(),teams={},script=digest(Path(__file__)))
    if not earlier:
        verify()
        report["animation"]={tag:digest(ROOT/(tag+"_poses.json")) for tag in TAGS}
        for tag in TAGS:fresh(tag)
    for team in ("adc","edp"):
        old=read(ORIGINAL/(team+"_poses.json"))
        versions={"Earlier":old}
        t=report["teams"][team]={}
        if not earlier:
            current=versions["Installed"]=fresh(team+"_0")
            t["comparison"]=compare(old,current)
            print(team,"movement change",t["comparison"]["Walk"],t["comparison"]["Run"],flush=True)
        for version,doc in versions.items():
            tests=t[version]={}
            for label in BOOTS:
                with np.load(ROOT/(team+"_"+label+".npz")) as arrays:
                    result=tests[label]=evaluate(doc,arrays)
                print(team,version,label,{k:r[0]["support"]["low"] for k,r in result.items()},flush=True)
    path=ROOT/("earlier.json" if earlier else "steps.json")
    independent(path,ROOT).write_text(json.dumps(report,indent=1))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--earlier",action="store_true")
    run(p.parse_args().earlier)
