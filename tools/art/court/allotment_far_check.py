"""Reduced garden meshes against both the original sites and the full geometry."""
import numpy as np
from allotment_far_project import (SOURCE,WORK,BUILD,TRIAL,CLOSE,NAMES,HERE,read,digest,verify)
from allotment_check import (RECIPE,POSES,VIEWS,frame,signature,check_run,GABLE,HIP,camera,pixels,
                              survey,measure,validate_counts,region)

SHOTS=tuple(k for k in POSES if len(VIEWS[k])==3 or k=="door")


def validate_model(name,original,small,old,new):
    if (any(original[k]!=small[k] for k in ("slots","sites","plot","gate","address","pivot_m"))
        or any(original["parts"][k]!=small["parts"][k] for k in ("ridges","apron"))
        or any(old[k]!=new[k] for k in ("pivot","address","hulls"))
        or any(old["mesh"][k]!=new["mesh"][k] for k in ("materials","slots","asset"))
        or new["mesh"]["nanite"] or new["hulls"] or small["triangles"]!=new["mesh"]["triangles"]
        or small["triangles"]!=sum(small["parts"].values()) or small["triangles"]>=.41*original["triangles"]):
        raise ValueError("Incompatible distance model "+name)


def views():
    return {k:frame(k,False,WORK,"Distance",SHOTS) for k in SHOTS}


def paired(pairs):
    return {k:(p,pairs[k][1]) for k,p in views().items()}


def compare(k,cam,plots,close,small,control):
    # Measure agreement in each plot individually. A small error across the
    # frame alone would miss a vanished crop or track in a wider view.
    diff=np.max(abs(close-small),axis=2)
    if k=="door":
        return {"outside":int((diff>22).sum())}
    out={}
    for plot in plots:
        if "40" in k and (plot["plot"]=="E2")!=k.startswith("shop"):
            continue
        for key in ("bed","yard"):
            box=region(cam,plot[key])
            before=np.max(abs(close[box]-control[box]),axis=2)>22
            if not before.any():
                raise ValueError("Missing original plot in "+k)
            delta=diff[box][before]
            out[plot["plot"]+key]=[round(float(np.mean(delta)),3),round(float(np.mean(delta>22)),4)]
    return out


def check(valid,pairs):
    verify(full=True)
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json")
        or signature(WORK,"Distance","views")!=digest(RECIPE)):
        raise ValueError("Recheck distance packages or cameras")
    check_run("Distance",TRIAL,WORK,HERE/"allotment_far.ps1",mesh=GABLE,additional=(HIP,),poses=SHOTS)
    a,b=(read(folder/"packages.json")["gardens"] for folder in (SOURCE,WORK))
    for name in NAMES:
        validate_model(name,read(CLOSE/(name+".json")),read(BUILD/(name+".json")),a[name],b[name])
    plots=survey()
    shots=paired(pairs)
    for name,counts in measure(shots,plots):
        validate_counts(name,counts)
    for key,(path,ref) in shots.items():
        close=pairs[key][0]
        meta=path.parent/(key+".json")
        if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>(WORK/"packages.json").stat().st_mtime_ns:
            raise ValueError("Stale distance capture "+key)
        valid(path,(1920,1080))
        cam=read(meta)
        camera(key,cam,read(close.parent/meta.name))
        stats=compare(key,cam,plots,pixels(close),pixels(path),pixels(ref))
        print(key,stats)
        if (key=="door" and stats["outside"]>2200 or key!="door" and
            any(mean>12 or fraction>.16 for mean,fraction in stats.values())):
            raise ValueError("Check the distance changes in "+key)
    return shots


if __name__=="__main__":
    from gallery import valid
    from allotment_check import check as original
    check(valid,original(valid))
