"""Keep the single-building and street views tied to the same checked corner house."""
from pathlib import Path
from math import atan2
import numpy as np
from PIL import Image
from linden_survey import HERE,BUILD,STUDIO,SITE,SURVEY,NAME,feature
from linden_house import plan
from rose_fit import corners
from rose_project import read,digest
from rose_row import OUT as ROW


def geometry():
    record=read(BUILD/(NAME+".json"))
    for path,sha in read(BUILD/"checked.json").items():
        if digest(Path(path))!=sha:
            raise ValueError("Changed model input "+path)
    polygon=feature("map.json","features",SITE)["polygon"]
    doc=plan(read(SURVEY/"walls.json"))
    if (doc!=read(BUILD/"plan.json") or doc["source"]!=record["source_sha256"]
        or record["building_id"]!=SITE or record["polygon_map_m"]!=polygon
        or record["entrances"]!=doc["entries"] or len(doc["entries"])!=4
        or record["centroid_map_m"]!=doc["centroid"] or len(record["slots"])!=8
        or len(record["openings"])!=31 or sum(q["lights"] for q in record["openings"].values())!=88
        or record["triangles"]!=119674):
        raise ValueError("Check the surveyed corner house and export")
    return corners(polygon,doc["centroid"])


def compare(path,reference):
    with Image.open(path) as a, Image.open(reference) as b:
        diff=np.max(abs(np.asarray(a,dtype=np.int16)[:,:,:3]-np.asarray(b,dtype=np.int16)[:,:,:3]),axis=2)
    count=int((diff[:,540:1380]>22).sum())
    print(path.stem,"centre",count)
    if count<5000:
        raise ValueError("Inspect the middle house in "+str(path))


def check(valid):
    geometry()
    fields=dict(model=digest(BUILD/"checked.json"),studio=digest(HERE/"linden_views.py"),
                street=digest(ROW/"scene.json"),seed=413,samples=20)
    if digest(ROW/"MillLane.blend")!=read(ROW/"scene.json")["scene"]:
        raise ValueError("Recheck the reference street")
    views={}
    images=set()
    for label,key in (("Hipped roof","Lane"),("Along the lane","Along"),("Front","House"),
                      ("Roof","Roof"),("Door","Corner"),("Balcony","Landing")):
        path=STUDIO/(key+".png")
        meta=read(path.with_suffix(".json"))
        if key=="Lane":
            fields.update({k:meta[k] for k in ("placement","door","yaw")})
            np.testing.assert_allclose(fields["yaw"],atan2(5,11),atol=1e-6)
        sha=digest(path)
        if any(meta[k]!=v for k,v in fields.items()) or sha!=meta["frame"] or sha in images:
            raise ValueError("Stale or repeated studio view "+key)
        images.add(sha)
        valid(path,(1920,1080))
        views[label]=path
        if key in ("Lane","Along"):
            old=ROW/(key+"_Mixed.png")
            cam=read(old.with_suffix(".json"))
            if (cam["scene"]!=fields["street"] or cam["frame"]!=digest(old) or cam["kit"]!="Mixed"
                or any(cam[k]!=meta[k] for k in ("eye","target","focal","seed","samples"))):
                raise ValueError("Unmatched street "+key)
            valid(old,(1920,1080))
            compare(path,old)
            views["Three gables" if key=="Lane" else "Along · gables"]=old
    print("PASS two paired rooflines and four details")
    return views


if __name__=="__main__":
    from gallery import valid
    check(valid)
