"""Verify four distinct sill treatments and the three reference camera pairs."""
from pathlib import Path
from dataclasses import asdict
import json
from collections import Counter
from PIL import Image
import numpy as np
from rose_project import WORK,BUILD,SURVEY,NAME,digest,read
from rose_house import House
from rose_check import STUDIO
from sill_form import PLACES,build
from sill_slots import street
from sill_distance import far
from rose_row import OUT,LOTS,plot,HERE

ROOT=WORK/"Sills"


def check_distance(site,recipe):
    metrics=read(ROOT/"distance.json")
    if (metrics["scene"]!=recipe["scene"] or metrics["file"]!=digest(ROOT/"RoseDistance.blend")
        or metrics["samples"]!=16 or any(digest(HERE/p)!=v for p,v in metrics["sources"].items())
        or metrics["cameras"]!={str(h):digest(WORK/"Rose"/f"game{h}.json") for h in (40,90,150)}):
        raise ValueError("Recheck projection against the saved game camera poses")
    for code,kind in PLACES.items():
        if kind=="empty":
            continue
        record=metrics["plants"][kind]
        if (record["triangles"]!=sum(far(site,code).tags.values()) or
            set(record["pixels"])!=set(metrics["cameras"])):
            raise ValueError("Check distance meshes")
        for row in record["pixels"].values():
            if (row["full"]<=0 or not .86<row["simple"]/row["full"]<1.14 or
                row["overlap"]<.81*row["full"] or row["difference"]>.24*row["full"]):
                raise ValueError("Compare plant silhouettes")


def check_row(valid):
    record=read(ROOT/"row.json")
    choices=street([plot(no).address for no in LOTS])
    uses=Counter(s.style for row in choices.values() for s in row if s.style!="empty")
    expected={key:[asdict(s) for s in row] for key,row in choices.items()}
    if (record["scene"]!=digest(ROOT/"SillRow.blend") or record["uses"]!=uses
        or record["plots"]!=json.loads(json.dumps(expected))
        or any(digest(Path(k))!=v for k,v in record["sources"].items())
        or read(OUT/"scene.json")["scene"]!=digest(OUT/"MillLane.blend")):
        raise ValueError("Check the three addresses and linked plants")
    views={}
    for k,label in (("Along","Neighbours"),("Tin","Ochre house")):
        path=ROOT/(k+".png")
        meta=read(path.with_suffix(".json"))
        old=read(OUT/(k+"_Mixed.json"))
        if (meta["frame"]!=digest(path) or meta["row"]!=digest(ROOT/"row.json")
            or old["scene"]!=digest(OUT/"scene.json") or old["frame"]!=digest(OUT/(k+"_Mixed.png"))
            or old["frame"]==meta["frame"]
            or any(meta[q]!=old[q] for q in ("eye","target","focal","seed","samples"))):
            raise ValueError("Check the linked plants in "+k)
        valid(path,(1920,1080))
        views[label]=path
    return views


def check(valid):
    recipe=read(ROOT/"set.json")
    if (digest(ROOT/"RoseSills.blend")!=recipe["scene"] or recipe["model"]!=digest(BUILD/"checked.json")
        or any(digest(Path(k))!=v for k,v in recipe["sources"].items())):
        raise ValueError("Inspect sill geometry and baseline")
    house=read(BUILD/(NAME+".json"))
    model=House(read(SURVEY/"walls.json"))
    for no,point in zip(PLACES,recipe["plots"],strict=True):
        opening=house["openings"][str(no)]
        model.begin(opening["wall"],"check")
        if (point["code"]!=no or point["kind"]!=PLACES[no]
            or point["anchor"]!=list(model.p(opening["x"],opening["sill"],0))
            or point["normal"]!=model.rows[opening["wall"]]["normal"]
            or point["triangles"]!=sum(build(model.doc["address"],no).tags.values())):
            raise ValueError("Check the sill register")
    results={}
    seen=set()
    for k,label in (("Sills","Mixed"),("Door","Porch"),("Lane","Street"),("Ivy","Ivy"),
                    ("Grass","Winter grass"),("Pots","Glaze and tin")):
        path=ROOT/(k+".png")
        valid(path,(1920,1080))
        meta=read(path.with_suffix(".json"))
        if (meta["frame"]!=digest(path) or meta["frame"] in seen or meta["samples"]!=16
            or meta["stage"]!=digest(ROOT/"set.json")):
            raise ValueError("Stale view "+k)
        seen.add(meta["frame"])
        results[label]=path
        if k in ("Sills","Door","Lane"):
            old=STUDIO/(k+".png")
            before=read(old.with_suffix(".json"))
            if (before["frame"]!=digest(old) or before["sky"]!=recipe["sky"] or before["model"]!=recipe["model"]
                or any(meta[q]!=before[q] for q in ("eye","centre","lens","samples"))):
                raise ValueError("Camera or lighting changed")
            valid(old,(1920,1080))
            with Image.open(path) as a,Image.open(old) as b:
                d=np.max(abs(np.asarray(a,dtype=np.int16)[:,:,:3]-np.asarray(b,dtype=np.int16)[:,:,:3]),axis=2)
            changed=int((d>22).sum())
            print(k,changed)
            if not 250<changed<180000:
                raise ValueError("Check isolated plant change "+k)
            results[{"Door":"Porch · boxes","Lane":"Street · boxes","Sills":"Same boxes"}[k]]=old
    check_distance(model.doc["address"],recipe)
    results.update(check_row(valid))
    return results


if __name__=="__main__":
    from gallery import valid
    check(valid)
