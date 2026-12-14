"""Check that the same nine addresses and view cameras drive both sets of frames."""
from dataclasses import asdict
from pathlib import Path
import json
from PIL import Image
import numpy as np
from bank_plots import row,WORK
from rose_row import digest,read,HERE
from lane_garden import choose

CAMERAS={"Along the street":"Approach","All nine":"Row","At the gate":"Gate"}


def check(valid):
    meta=WORK/"scene.json"
    data=read(meta)
    checked=read(WORK/"checked.json")
    if checked["scene"]!=digest(meta) or checked["script"]!=digest(HERE/"bank_readback.py"):
        raise ValueError("Reopen the street")
    openings=read(WORK/"openings.json")
    if openings["scene"]!=digest(meta) or openings["script"]!=digest(HERE/"bank_slots.py"):
        raise ValueError("Repeat the opening checks")
    verify_slots(openings)
    for table in (data["inputs"],data["exterior"]["scans"]):
        for path,sha in table.items():
            if digest(Path(path))!=sha:
                raise ValueError(path)
    for key,control in (("Mixed",False),("Cycle",True)):
        lots=row(control)
        batch=data["batches"][key]
        if [r["parcel"] for r in batch]!=json.loads(json.dumps([asdict(p) for p in lots])):
            raise ValueError("Plot data changed "+key)
        for lot,record in zip(lots,batch):
            labels=record["labels"]
            expected=dict(main=1,stack=1,loft=int(bool(lot.dormer_x)),gable=int(lot.boarded),
                          hatch=int(bool(lot.house.lights)),leaves=len(lot.house.shutters),
                          box=len(lot.house.planters))
            if any(labels.count(label)!=n for label,n in expected.items()):
                raise ValueError((key,lot.no))
            contacts=checked["checks"][key]["contacts"]
            if bool(contacts.get(str(lot.no),0))!=bool(lot.boarded or lot.dormer_x):
                raise ValueError("Unverified trim")
    yards=data["exterior"]["yards"]
    if len(yards)!=9:
        raise ValueError("Missing garden")
    for lot,yard in zip(row(),yards):
        if yard["settings"]!=json.loads(json.dumps(asdict(choose(lot.house.address)))):
            raise ValueError(lot.no)
        x,y,_=lot.position
        if yard["door"]!=[x,y+3.024]:
            raise ValueError("Check front path")
    result={}
    seen=set()
    for label,pose in CAMERAS.items():
        files=[]
        images=[]
        camera=None
        for key in ("Mixed","Cycle"):
            path=WORK/(pose+"_"+key+".png")
            meta_frame=read(path.with_suffix(".json"))
            view={k:meta_frame[k] for k in ("eye","target","lens")}
            if camera is None:
                camera=view
            expected=dict(**camera,key=key,seed=465,samples=12,scene=digest(meta),frame=digest(path))
            if expected!=meta_frame or expected["frame"] in seen:
                raise ValueError(path)
            seen.add(expected["frame"])
            valid(path,(1920,1080))
            files.append(path)
            with Image.open(path) as image:
                images.append(np.asarray(image,dtype=np.int16)[:,:,:3])
        delta=np.abs(images[0]-images[1]).max(axis=2)
        count=int((delta>22).sum())
        if count<10000:
            raise ValueError("Check changed house surfaces "+pose)
        print("Changed pixels",pose,count)
        result[label]=tuple(files)
    return result


def verify_slots(report):
    addresses=report["addresses"]
    if set(addresses)!={lot.house.address for lot in row()}:
        raise ValueError("Wrong addresses")
    objects=set()
    total=0
    for lot in row():
        key=lot.house.address
        record=addresses[key]
        expected={f"{key}/W/{n}/{name}":n for name,sites in
                  (("box",lot.house.planters),("leaves",lot.house.shutters)) for n in sites}
        actual=record["fittings"]
        if (record["plot"]!=json.loads(json.dumps(asdict(lot))) or len(actual)!=len(expected)
            or {item["id"]:item["opening"] for item in actual}!=expected):
            raise ValueError("Changed window address "+key)
        for item in actual:
            if not item["intersects_shell"] or item["object"] in objects:
                raise ValueError("Detached or duplicated "+item["id"])
            objects.add(item["object"])
        total+=len(actual)
    if not total or report["individual"]!=total or report["cumulative"]!=total:
        raise ValueError("Incomplete removal test")


if __name__=="__main__":
    from gallery import valid
    check(valid)
