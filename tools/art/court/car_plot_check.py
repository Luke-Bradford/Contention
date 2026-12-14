"""Compare the old UV raster and a wall-only weather field at each upper window."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from car_plot_survey import SITE,OUT
from field_snapshot import digest,ROOT
from wall_weather import bake,PROFILES
from weather_check import samples


def seam(p,n,w,opening):
    """Walk down the wall and locate the actual interior-to-exterior UV boundary."""
    size=p.shape[0]
    lo,hi=np.asarray(w["uv"])*size
    x=opening["x"]
    j=int(lo[0]+(hi[0]-lo[0])*x/w["span"])
    rows=np.arange(int(lo[1]),int(hi[1]))
    z=(hi[1]-rows-.5)*w["height"]/(hi[1]-lo[1])
    below=(opening["sill"]-z)
    take=(below>.12)&(below<1.25)
    rows,z=rows[take],z[take]
    depth=(w["origin"]-p[rows,j,:2])@w["normal"]
    direction=n[rows,j,:2]@w["normal"]
    room=(depth>.4)&(direction<-.95)
    wall=(abs(depth)<.01)&(direction>.95)
    crosses=np.flatnonzero(room[:-1]&wall[1:])
    if len(crosses)!=1:
        raise ValueError(f"Expected one room boundary under window at {w['index']}/{x}")
    i=int(crosses[0])
    return float(depth[i]),z[i:i+2]


def delta(a,w,x,z):
    pair=samples(a,w,x,z)[:,0]
    return round(float(abs(pair[0]-pair[1])),5)


def audit():
    sys.path.insert(0,str(ROOT/"tools/unreal"))
    import building_age as old
    doc=json.loads((OUT/"walls.json").read_bytes())
    work=Path("D:/Contention/work")
    path=work/"assets-r20-map01-buildings/glb"/(SITE+"_lod0.glb")
    mask=work/"695/masks"/(SITE+"_Ageing.png")
    if digest(path)!=doc["source"] or doc["address"]!="greybox_01/"+SITE:
        raise ValueError("Rebuild the house survey")
    with Image.open(mask) as im:
        if im.size!=(2048,2048):
            raise ValueError("Check original atlas")
        ref=np.asarray(im)
    p,n,_=old.rasterise(old.load_glb(str(path)),ref.shape[0])
    windows=[]
    for w in doc["walls"]:
        for o in w["windows"]:
            if o["sill"]<3:
                continue
            d,z=seam(p,n,w,o)
            windows.append(dict(wall=w["index"],x=o["x"],sill=o["sill"],depth=round(d,4),
                                heights=z.tolist(),old=delta(ref,w,o["x"],z)))
    if len(windows)!=13:
        raise ValueError("Check the openings against the survey")
    print("Original",len(windows),"windows",min(r["old"] for r in windows),max(r["old"] for r in windows))
    for key in PROFILES:
        rain,_=bake(doc,key,address=doc["address"])
        for r in windows:
            r[key]=delta(rain,doc["walls"][r["wall"]],r["x"],r["heights"])
        print(key,"maximum change in dirt field",max(r[key] for r in windows))
        if any(r[key]>.10 for r in windows):
            raise ValueError("Wall weathering shows an abrupt change")
    report=dict(survey=digest(OUT/"walls.json"),mask=digest(mask),windows=windows)
    (OUT/"seams.json").write_text(json.dumps(report,indent=1))
    return report


if __name__=="__main__":
    audit()
