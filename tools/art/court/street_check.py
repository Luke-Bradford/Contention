"""Read back surveyed positions before replacing the lead village study."""
from pathlib import Path
from dataclasses import asdict
import json
from street_lots import row,lots,inputs,read,digest,SOURCE,OUT
from bank_check import check,CAMERAS


def inspect(record):
    parcels=list(lots())
    if record["parcels"]!=json.loads(json.dumps([asdict(p) for p in parcels])):
        raise ValueError("Plot boundaries changed")
    if set(record["clear"])!={str(p.number) for p in parcels} or min(record["clear"].values())<.2:
        raise ValueError("Check plot clearance")
    for old,p,yard in zip(row(),parcels,record["gardens"],strict=True):
        if (record["moved"].get("Bank Mixed "+str(p.number)+" main")!=p.number or
            yard["settings"]["address"]!=old.house.address or tuple(yard["door"])!=p.start or
            abs(yard["door"][0]-yard["settings"]["setback"]-p.fence)>.00001 or
            ((p.start!=p.door)!=(abs(p.angle)==90))):
            raise ValueError("Check garden "+str(p.number))


def card(valid,image,pairs):
    info=read(OUT/"plots.json")
    inspect(info)
    if (info["inputs"]!=inputs() or digest(OUT/"Plots.blend")!=info["scene"] or
        any(digest(Path(p))!=sha for p,sha in info["scans"].items())):
        raise ValueError("Rebuild uneven lots")
    latest,control={},{}
    for label in ("All nine","Along the street","At the gate"):
        key=CAMERAS[label]
        source=pairs[label][1]
        path=OUT/(key+".png")
        a,b=(read(p.with_suffix(".json")) for p in (source,path))
        if (not all(abs(x-y)<.00001 for x,y in zip(a["eye"],b["eye"],strict=True)) or
            any(a[k]!=b[k] for k in ("target","lens","samples","seed")) or
            digest(path)!=b["frame"] or digest(source)!=a["frame"] or a["frame"]==b["frame"] or
            b["checks"]!=digest(OUT/"plots.json")):
            raise ValueError("Check matched camera "+key)
        valid(path,(1920,1080))
        latest[label]=image(path)
        control[label]=image(source)
    return dict(name="Nine houses",source="Blender · street layout",primary="By address",
                baseline="Three on repeat",views=latest,installed=control,
                note="Two cottages turn sideways on wider plots. Follow the paths to their doors. Compare the rooflines, garden walls and gaps along the street.")


def publish():
    from gallery import SITE,refresh_review,valid
    def apply(doc,image):
        rows=doc["review"]["village"]
        idx,=[i for i,item in enumerate(rows) if item["name"]=="Nine houses"]
        rows[idx]=card(valid,image,check(valid))
        from street_show import RECORD,install
        if RECORD.is_file():install(doc,image)
    refresh_review(SITE,apply)


if __name__=="__main__":publish()
