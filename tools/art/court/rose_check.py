"""Validate the source bundle and the five Cycles studio views before publication."""
from pathlib import Path
import numpy as np
from PIL import Image

from rose_project import HERE,NAME,WORK,BUILD,SURVEY,read,digest,SITE
from rose_house import House,LAYERS

STUDIO=WORK/"Studio"
LABELS={"House":"Lane","Windows":"Sills","Porch":"Door","Roof":"Roof","Back":"Wing"}


def geometry():
    signed=read(BUILD/"checked.json")
    for path,sha in signed.items():
        if digest(Path(path))!=sha:
            raise ValueError("Changed Rose source "+path)
    doc=read(SURVEY/"walls.json")
    plan=House(doc)
    record=read(BUILD/(NAME+".json"))
    info=read(BUILD/"charts.json")
    if (record["source_sha256"]!=doc["source"] or record["centroid_map_m"]!=doc["centroid"] or
        record["name"]!=NAME or record["building_id"]!=SITE or record["polygon_map_m"]!=plan.feature["polygon"] or
        info["walls"]!=digest(SURVEY/"walls.json") or info["seams"]!=digest(SURVEY/"seams.json") or
        info["fields"]!=digest(BUILD/"channels.npz") or info["generator"]!=digest(HERE/"rose_weather.py")):
        raise ValueError("Rebuild the house on its own footprint")
    windows=record["openings"]
    wanted={str(16*w["index"]+k+1):(w["index"],o["x"],o["sill"]) for w in doc["walls"]
            for k,o in enumerate(w["windows"]) if o["kind"]!="door"}
    if (wanted!={k:(v["wall"],v["x"],v["sill"]) for k,v in windows.items()} or len(wanted)!=29 or
        sum(a["lights"] for a in windows.values())!=75 or set(record["slots"])!=set(LAYERS)):
        raise ValueError("House register")
    with np.load(BUILD/"channels.npz") as channels:
        for layer in ("Rain","Coat"):
            with Image.open(BUILD/(layer+".png")) as img:
                data=np.asarray(img)[:,:,:3]
                if data.shape!=channels[layer].shape or not np.array_equal(data,channels[layer]):
                    raise ValueError("Incorrect "+layer+" colour space, orientation or content")
    print("PASS Rose survey, 29 openings and linear material channels")


def check(valid):
    geometry()
    images={}
    hashes=set()
    for label,name in LABELS.items():
        path=STUDIO/(name+".png")
        row=read(path.with_suffix(".json"))
        if (row["frame"]!=digest(path) or row["studio"]!=digest(HERE/"rose_render.py") or
            row["model"]!=digest(BUILD/"checked.json") or row["samples"]<16 or row["frame"] in hashes):
            raise ValueError("Stale or duplicate studio view "+label)
        valid(path,(1920,1080))
        hashes.add(row["frame"])
        images[label]=path
    print("PASS five Blender house views")
    return images


if __name__=="__main__":
    from gallery import valid
    check(valid)
