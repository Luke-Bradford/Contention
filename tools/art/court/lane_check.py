"""Require the same studio houses and camera settings on both sides of the garden comparison."""
from pathlib import Path
import json
from dataclasses import asdict
from PIL import Image
import numpy as np
from lane_garden import choose,build
from rose_row import LOTS,plot
from linden_survey import STUDIO
from rose_project import read,digest

OUT=STUDIO.parent/"Gardens"


def check(valid):
    layout=read(OUT/"layout.json")
    if layout["house"]!=digest(STUDIO/"Lane.json") or digest(OUT/"Gardens.blend")!=layout["scene"]:
        raise ValueError("Check the base street and gardens")
    for path,sha in layout["sources"].items():
        if digest(Path(path))!=sha:
            raise ValueError("Changed garden input "+path)
    for no,record in zip(LOTS,layout["lots"],strict=True):
        g=choose(plot(no).address)
        if record["settings"]!=json.loads(json.dumps(asdict(g))):
            raise ValueError("Changed address choices")
        m=build(g,*record["door"],record["limits"])
        if m.tags!=record["parts"]:
            raise ValueError("Different model parts")
    shots={}
    unique=set()
    for key,label in (("Lane","Gardens"),("Along","Along the lane"),("Gate","Brick wall"),("Rails","Paling")):
        path=OUT/(key+".png")
        cam=read(path.with_suffix(".json"))
        valid(path,(1920,1080))
        if (cam["frame"]!=digest(path) or cam["frame"] in unique or cam["layout"]!=digest(OUT/"layout.json")
            or cam["samples"]!=20 or cam["seed"]!=413):
            raise ValueError("Stale or duplicate garden image "+key)
        shots[label]=path
        unique.add(cam["frame"])
        if key in ("Lane","Along"):
            original=STUDIO/(key+".png")
            before=read(original.with_suffix(".json"))
            if before["frame"]!=digest(original) or any(before[k]!=cam[k] for k in ("eye","target","focal","seed","samples")):
                raise ValueError("Camera or reference changed")
            with Image.open(original) as a,Image.open(path) as b:
                diff=np.max(abs(np.asarray(a,dtype=np.int16)[:,:,:3]-np.asarray(b,dtype=np.int16)[:,:,:3]),axis=2)
            upper,lower=(int((diff[y:stop]>22).sum()) for y,stop in ((0,395),(595,1080)))
            print(key,"upper/lower",upper,lower)
            if lower<45000 or upper>lower*.12:
                raise ValueError("Check garden placement, camera and roofline")
            shots["Open plots" if key=="Lane" else "Along · open"]=original
    return shots


if __name__=="__main__":
    from gallery import valid
    check(valid)
