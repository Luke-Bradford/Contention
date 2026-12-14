"""Proof for the same cabs with identical materials, first common then individual luggage."""
import json,re
from math import cos,sin,radians
import numpy as np
from fleet_check import PARK,project,same_camera,difference
from nose_check import parked_frames
from rim_check import SCENARIO
from front_check import BAD
from haul_project import WORK,HERE,FROM,PLAN,KINDS,read,digest,ids,verify
from gallery import valid

VIEWS=read(HERE/"haul_views.json")
HEIGHT=("game40","game90","game150","game40Sun","game90Sun")


def audit(mode,full=False):
    verify(mode,full=full)
    if mode=="Repeat":return
    folder=WORK/mode
    log=(folder/"Import.log").read_text(encoding="utf-8-sig")
    if re.search(BAD+r"|nearly zero tangents",log) or "Verified roof attachments "+mode not in log:
        raise ValueError("Check import "+mode)
    models=read(folder/"model.json")["models"]
    if set(models)!=set(ids(mode)):raise ValueError("Unexpected IDs")
    for (k,name),pose in zip(KINDS.items(),PARK,strict=True):
        if k not in models:continue
        row=models[k]
        group=read(PLAN)["models"][name]
        if (row["counts"]!=[r["triangles"] for r in group] or list(pose)!=row["pose"]
            or not row["model"].endswith(f"/SM_Haul_{name}.SM_Haul_{name}")):
            raise ValueError("Check model "+name)


def variation(a,b):
    different={k for k in set(a)|set(b) if a.get(k,[None])[0]!=b.get(k,[None])[0]}
    if different:raise ValueError(("Unequal originals",sorted(different)[:4]))


def centres(cam):
    result=[]
    for x,y,z,yaw in PARK:
        a=radians(yaw)
        i,j,scale=project(cam,(x-37*cos(a),y-37*sin(a),z+116,yaw))
        radius=round(.77*scale)
        result.append((round(i),round(j),radius))
    return result


def aim(key,cam):
    # Calculate the actual roof projection from the independently recorded Unreal camera.
    number=int(key[4 if key.startswith("roof") else 3]) if key.startswith(("roof","end")) else 1
    x,y,_=centres(cam)[number]
    if abs(x-960)>2 or abs(y-540)>2:raise ValueError(("Roof off centre",key,x,y))


def compare(mask,cam):
    if mask.shape!=(1080,1920):raise ValueError("Check screen")
    hits=[]
    for x,y,r in centres(cam):
        if not r>2 or not (r<x<1920-r and r<y<1080-r):raise ValueError("Load off screen")
        hits.append(int(mask[y-r:y+r,x-r:x+r].sum()))
    return hits


def measure(groups):
    a,b=groups["Repeat"],groups["Packed"]
    result={}
    for k,(_,cam) in a.items():
        if not all(same_camera(g[k][1],cam) for g in groups.values()):raise ValueError("Camera drift "+k)
        if k.startswith(("roof","end","close","repeat")):aim(k,cam)
        mask=difference(a[k][0],b[k][0])
        values=dict(changed=int(mask.sum()))
        if k in ("group","groupSun",*HEIGHT):
            hits=compare(mask,cam)
            print("Luggage",k,hits,flush=True)
            if min(hits)<(2 if k in HEIGHT else 280):raise ValueError("Inspect roofs "+k)
            values["roofs"]=hits
        if k.startswith(("roof","end")):
            core=int(mask[310:752,501:1419].sum())
            if core<14000:raise ValueError("Check luggage "+k)
            values["core"]=core
        result[k]=values
    for mode,views in groups.items():
        if not all(same_camera(views["close0"][1],views[k][1]) for k in ("close1","close2","repeat","roof1")):
            raise ValueError("Drifting roof")
        detail=[int(difference(views["close0"][0],views[k][0]).sum()) for k in ("close1","close2","repeat")]
        print("Distance changes",mode,detail,flush=True)
        if not detail[2]<min(detail[:2]) or min(detail[:2])<500:raise ValueError("Inspect detail settings")
        result[mode]=detail
    # Independent projects carry the same centre and right model in the two parked layouts.
    if set(groups)==set(FROM):
        mixed=groups["Mixed"]
        absent=int(difference(mixed["roof0"][0],b["roof0"][0])[306:750,512:1410].sum())
        pair=[int(difference(mixed[f"roof{i}"][0],b[f"roof{i}"][0])[378:655,752:1178].sum()) for i in (1,2)]
        print("Different paint and luggage",absent,pair,flush=True)
        if absent<24000 or max(pair)>.25*absent:raise ValueError("Check the shared models")
        result["matched"]=[absent,*pair]
    return result


def take(mode):
    return parked_frames(WORK,mode,valid,"haul.ps1","haul_views.json",VIEWS,SCENARIO)


def receipt(mode):
    home=WORK/mode
    return [digest(p) for p in (home/"copy.json",home/"model.json",HERE/"haul_project.py",HERE/"verge_project.py")]


def preflight(mode):
    audit(mode,True)
    (WORK/mode/"checked.json").write_text(json.dumps(receipt(mode)))
    print("Checked",mode,flush=True)


def records(full=False,pair=False):
    modes=("Repeat","Packed") if pair else tuple(FROM)
    for mode in modes:
        checked=WORK/mode/"checked.json"
        if full and (not checked.exists() or read(checked)!=receipt(mode)):preflight(mode)
        if read(checked)!=receipt(mode):raise ValueError("Verify the complete copy "+mode)
        audit(mode)
    variation(*(read(WORK/mode/"copy.json") for mode in ("Repeat","Packed")))
    groups={mode:take(mode) for mode in modes}
    values=measure(groups)
    record=dict(stats=values,inputs={m:digest(WORK/m/"model.json") for m in modes},
                shots={m:{k:[digest(p),cam] for k,(p,cam) in g.items()} for m,g in groups.items()})
    target=WORK/("pair.json" if pair else "review.json")
    if full:target.write_text(json.dumps(record,indent=1))
    if read(target)!=record:raise ValueError("Review matching loads")
    return groups


if __name__=="__main__":records(True)
