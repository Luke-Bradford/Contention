"""Numeric regressions for the Brodek chart collision and drainage behaviour."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from field_snapshot import ROOT,digest
from wall_weather import BUILD,PROFILES


def samples(a,w,x,z):
    scale=a.shape[1]/2048
    lo,hi=np.array(w["uv"])*2048
    j=np.floor((lo[0]+(hi[0]-lo[0])*np.asarray(x)/w["span"])*scale).astype(int)
    i=np.floor((hi[1]-(hi[1]-lo[1])*np.asarray(z)/w["height"])*scale).astype(int)
    return a[i,j].astype(float)/255.


def steps(a,w):
    # Test under the four upper-storey sills at the height of the old room boxes.
    x=[o["x"] for o in w["windows"] if o["sill"]>3.]
    return np.abs(samples(a,w,x,2.9)[:,0]-samples(a,w,x,2.86)[:,0])


def measure(rain,coat,w):
    steps_at_box=steps(rain,w)
    x=np.linspace(.2,w["span"]-.2,500)
    ground=samples(rain,w,x,.09).mean(axis=0)[0]
    upper=samples(rain,w,x,2.92).mean(axis=0)[0]
    pipe=samples(rain,w,w["pipes"][0],.65)[0]
    if len(steps_at_box)!=4 or max(steps_at_box)>.10:
        raise ValueError("Interior seam is visible in rain field")
    if ground<upper+.20 or pipe<upper+.13:
        raise ValueError("Missing ground or downpipe weathering")
    x=x[None,:]
    z=np.linspace(.35,2.2,110)[:,None]
    flakes=(samples(coat,w,x,z)[:,:,1]>.5).mean()
    return dict(steps=steps_at_box.round(4).tolist(),base=round(float(ground),4),
                wall=round(float(upper),4),pipe=round(float(pipe),4),chips=round(float(flakes),5))


def audit(folder=BUILD):
    w=json.loads((folder/"walls.json").read_bytes())["walls"][2]
    if w["index"]!=2 or w["normal"]!=[0.,1.]:
        raise ValueError("Check the wall survey")
    record=json.loads((folder/"weather.json").read_bytes())
    stats={}
    for key in PROFILES:
        layers=[]
        for channel in ("Rain","Coat"):
            f=folder/(channel+key+".png")
            if digest(f)!=record["masks"][f.name]:
                raise ValueError("Rebuild "+f.name)
            with Image.open(f) as im:
                if im.mode!="RGB" or im.size!=(4096,2048):
                    raise ValueError("Invalid texture "+f.name)
                layers.append(np.array(im))
        stats[key]=measure(*layers,w)
    if stats["Granary"]["chips"]<=stats["Loft"]["chips"]+.01:
        raise ValueError("Workroom and residential wear do not separate")
    print("Wall fields",stats)
    return stats


def original():
    # Optional forensic check against the unmodified Run 20 source. The new
    # generator never imports the renderer or its face-by-face rasterisation.
    sys.path.insert(0,str(ROOT/"tools/unreal"))
    import building_age as old
    work=Path("D:/Contention/work")
    path=work/"assets-r20-map01-buildings/glb/village_house_1_lod0.glb"
    w=json.loads((BUILD/"walls.json").read_bytes())["walls"][2]
    p,n,_=old.rasterise(old.load_glb(str(path)),1024)
    print("Room overlap, map +Y wall, station 4.42 m")
    for z in (3.65,3.20,2.95,2.84):
        y,x=round((1-z/9)*246+4),round((688+4.42*27)/2)
        print(z,"m",round(float(p[y,x,1]),3),"Y, normal",n[y,x].tolist())
    with Image.open(work/"695/masks/village_house_1_Ageing.png") as im:
        print("Original discontinuities",steps(np.asarray(im),w).round(4).tolist())


if __name__=="__main__":
    if "--diagnose" in sys.argv:
        original()
    audit()
