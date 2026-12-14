"""Verify the body intervention, cameras and visibility in the two private Battle projects."""
import json,re,sys
import numpy as np
from carrier_project import WORK,MODES,PLAN,SOURCE,HERE,read,digest,verify
from drive_check import capture,camera,pairs,LIGHT,SUN
from driver_check import rgb,delta
from front_check import BAD
from field_check import signature
from gallery import valid

SCRIPT="carrier.ps1"
VIEWS=read(HERE/"carrier_views.json")
SHEET=("hatch","carrier","basket","fasteners","flap","hatchSun","carrierSun")


def inputs(full=False):
    for mode in MODES:verify(mode,full=full)
    a,b=[read(WORK/m/"copy.json") for m in MODES]
    if {k:r[:2] for k,r in a.items()}!={k:r[:2] for k,r in b.items()}:
        raise ValueError("Different base cab")
    home=WORK/"Current"
    log=(home/"Import.log").read_text(encoding="utf-8-sig")
    if re.search(BAD+r"|nearly zero (?:tangents|normals|bi-normals)",log) or "Verified rear carrier" not in log:
        raise ValueError("Check import")
    base=read(SOURCE/"model.json")["drawn"]
    original=read(SOURCE/"normals.json")["levels"]
    update=read(home/"model.json")
    for i,row in enumerate(read(PLAN)["levels"]):
        if row["original"]!=base["lods"][i]["tris"] or row["original"]+row["added"]!=row["triangles"]:
            raise ValueError("Changed donor")
        base["lods"][i]["tris"]=row["triangles"]
        for j,part in enumerate(update["levels"][i]):
            prior=original[i][j]
            if (part["triangles"]!=prior["triangles"]+(row["added"] if not j else 0) or
                part["short"] or part["bad"]!=prior["bad"] or part["bounds"]!=prior["bounds"]):
                raise ValueError(("Check buffer",i,j))
    if base!=update["drawn"]:raise ValueError("Unexpected cab readback")


def frames(mode,valid):
    static=WORK/"Stills"
    root=static/mode
    text=capture(static,mode,SCRIPT,["overcast",LIGHT,SUN],work=WORK)
    if (signature(static,mode,"views")!=digest(HERE/"carrier_views.json")
        or text.count("taken with size: 1920 x 1080")!=len(VIEWS)
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",text)!=list(VIEWS)
        or "Orders: move squads" in text):
        raise ValueError("Check stills "+mode)
    shots={}
    for i,key in enumerate(VIEWS,1):
        path=root/f"{mode}_{i:02}_{key}.png"
        meta=root/(key+".json")
        if not (WORK/mode/"model.json").stat().st_mtime_ns<meta.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError("Stale "+key)
        valid(path,(1920,1080))
        data=read(meta)
        label="sun" if key.endswith("Sun") else key
        camera(label,data,{label:VIEWS[key]})
        shots[key]=(path,data)
    return shots



def measure(a,b):
    stats={}
    for key in VIEWS:
        pairs(a[key][1],b[key][1])
        mask=delta(a[key],b[key])>22
        inside=int(mask.sum())
        stats[key]=inside
        if key.startswith("game"):
            local=int(mask[380:650,825:1140].sum())
            print("Height",key,local,inside-local,flush=True)
            if local<5 or inside-local>60:raise ValueError("Check height "+key)
        if key in SHEET and inside<10000:raise ValueError("Missing rear trim "+key)
    for name,group in zip(MODES,(a,b)):
        counts=[]
        for k in ("hatch","close1","close2","repeat"):
            pairs(group["close0"][1],group[k][1])
            counts.append(int((delta(group["close0"],group[k])>22).sum()))
        print(name,"Auto, middle, far, repeat",counts,flush=True)
        if counts[-1]>=min(counts[1:3]) or min(counts[1:3])<1000:raise ValueError("Inspect detail")
        stats[name]=counts
    print("Rear cameras",{k:stats[k] for k in SHEET},flush=True)
    return stats


def review(publish=False):
    inputs(publish)
    table={m:frames(m,valid) for m in MODES}
    stats=measure(table["Control"],table["Current"])
    record=dict(stats=stats,models={m:digest(WORK/m/"model.json") for m in MODES},
                shots={m:{k:digest(p) for k,(p,_) in shots.items()} for m,shots in table.items()})
    dest=WORK/"review.json"
    if publish:dest.write_text(json.dumps(record,indent=1))
    if read(dest)!=record:raise ValueError("Review carrier captures")
    return table


if __name__=="__main__":review(True)
