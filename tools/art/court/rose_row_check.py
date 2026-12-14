"""Verify the dressing study's three lots, camera pairs and shared mesh before review."""
from dataclasses import asdict
import json
from pathlib import Path
from PIL import Image
import numpy as np
from rose_project import FIELD
from rose_row import BUILD,HERE,LOTS,OUT,plot,digest,read

STREET={"Varied":"Lane_Mixed","Identical":"Lane_Repeated","Along the lane":"Along_Mixed",
        "Along · identical":"Along_Repeated","Vine":"Vine_Mixed","Porch":"Gable_Mixed","Window boxes":"Tin_Mixed"}


def check(valid):
    inputs=read(OUT/"plots.json")
    scene=read(OUT/"scene.json")
    if (inputs["recipe"]!=digest(HERE/"rose_row.py") or inputs["model"]!=digest(BUILD/"checked.json")
        or scene["render"]!=digest(HERE/"rose_terrace.py") or scene["edge"]!=digest(HERE/"rose_edge.py")
        or scene["studio"]!=digest(HERE/"rose_render.py") or scene["plots"]!=digest(OUT/"plots.json")
        or scene["scene"]!=digest(OUT/"MillLane.blend") or scene["base"]!="Shared_main"
        or len(set(map(tuple,scene["offsets"])))!=3 or
        any(digest(FIELD/"Build"/key)!=v for key,v in scene["planting"].items())):
        raise ValueError("Check the sources of the linked house study")
    fields=set()
    for no in LOTS:
        p=plot(no)
        info=inputs["plots"][p.name]
        if (json.loads(json.dumps(asdict(p)))!=info["settings"] or
            digest(OUT/(p.name+".npz"))!=info["maps"]):
            raise ValueError("Mismatched survey or material fields")
        fields.add(info["maps"])
        for batch,finish in (("Mixed",p.name),("Repeated",plot(LOTS[-1]).name)):
            if sum(x.split(".")[0]==f"{no} {finish} main" for x in scene["objects"][batch])!=1:
                raise ValueError("Missing placement")
    if len(fields)!=3:
        raise ValueError("Repeated wear")
    poses={}
    found={}
    unique=set()
    for label,key in STREET.items():
        pose,kit=key.split("_")
        path=OUT/(key+".png")
        meta=read(path.with_suffix(".json"))
        cam={k:meta[k] for k in ("eye","target","focal")}
        if (meta!=dict(**poses.setdefault(pose,cam),kit=kit,seed=413,samples=20,
                       frame=digest(path),scene=digest(OUT/"scene.json")) or meta["frame"] in unique):
            raise ValueError("Camera drift, duplicate or stale view "+key)
        unique.add(meta["frame"])
        valid(path,(1920,1080))
        found[label]=path
    for x,y in (("Varied","Identical"),("Along the lane","Along · identical")):
        with Image.open(found[x]) as a,Image.open(found[y]) as b:
            diff=np.max(abs(np.asarray(a,dtype=np.int16)[:,:,:3]-np.asarray(b,dtype=np.int16)[:,:,:3]),axis=2)
        before,after=[int(np.sum(area>22)) for area in (diff[:,:460],diff[:,860:])]
        print(x,"left and right areas",before,after)
        if after<5000 or before>after*.15:
            raise ValueError("Check the unchanged ochre house and surrounding plots")
    print("PASS three lots, two paired street views and three details")
    return found


if __name__=="__main__":
    from gallery import valid
    check(valid)
