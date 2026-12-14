"""Check paired Battle cameras and local visibility, including off-site and return controls."""
import json
import numpy as np
from PIL import Image
from field_check import signature
from linden_density import project
from rose_battle import check_run,match,frame
from frontage_project import HERE,WORK,BASE,TRIAL,PLANTS,GABLE,HIP,BUILD,LEVEL,NAMES,read,verify,digest

POSES=("game150","game90","game40","game150Car","game90Car","game40Car","front","walk","returnWall",
       "pinkGarden","yard","corner","steps","along","side","cornerGarden","grocer","repeat",
       "frontSun","pinkGardenSun","cornerGardenSun","stepsSun","game40Sun","game40CarSun")


def photographs(key,valid):
    cams=[WORK/s/(key+".json") for s in ("Frontage","Control")]
    a,b=map(read,cams)
    match(key.replace("Car",""),a,b,{})
    if key.startswith("game"):
        match(key.replace("Car",""),a,read(PLANTS/"Bloom"/(key+".json")),{})
    if key=="repeat":
        for p in cams:
            match("steps",read(p),read(p.with_name("steps.json")),{})
    paths=tuple(frame(key,k,WORK,"Frontage",POSES) for k in (False,True))
    images=[]
    for p,cam in zip(paths,cams,strict=True):
        if (p.stat().st_mtime_ns<cam.stat().st_mtime_ns or
            cam==cams[0] and cam.stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns):
            raise ValueError("Recapture "+key)
        valid(p,(1920,1080))
        with Image.open(p) as im:
            images.append(np.asarray(im,dtype=np.int16)[:,:,:3])
    return paths,images,a


def at_height(camera,gate):
    # Only count the approach and frontage of the selected plot in the overview.
    coords=[project(camera,(gate[0]+x,gate[1]+y,z))
            for x in (-3.75,8.65) for y in (-7.7,8.1) for z in (.1,1.6)]
    lo=np.maximum(np.floor(np.min(coords,axis=0)),0).astype(int)
    hi=np.minimum(np.ceil(np.max(coords,axis=0)),camera["output_size"]).astype(int)
    if np.any(hi<=lo):
        raise ValueError("Frontage is off screen")
    return np.s_[lo[1]:hi[1],lo[0]:hi[0]]


def check(valid):
    verify(full=True)
    if signature(WORK,"","packages")!=digest(WORK/"packages.json"):
        raise ValueError("Garden import changed")
    for mode,folder in (("Control",BASE),("Frontage",TRIAL)):
        check_run(mode,folder,WORK,HERE/"frontage.ps1",mesh=HIP,additional=(GABLE,),poses=POSES)
    data=read(WORK/"packages.json")
    plots=read(WORK/"survey.json")["houses"]
    for name,plot in zip(NAMES,plots,strict=True):
        spec=read(BUILD/(name+".json"))
        rec=data["gardens"][name]
        if (spec["gate"]!=plot["gate"] or rec["pivot"]!=[*plot["gate"],.1] or
            rec["address"]!=plot["address"] or rec["hulls"] or rec["mesh"]["triangles"]!=spec["triangles"]):
            raise ValueError("Check "+name)
    if data["files"][LEVEL]!=digest(TRIAL/LEVEL):
        raise ValueError("Check map")
    pairs={}
    stats={}
    for key in POSES:
        paths,images,cam=photographs(key,valid)
        pairs[key]=paths
        delta=np.abs(images[0]-images[1]).max(axis=2)
        entry=stats[key]=dict(total=int((delta>22).sum()))
        if key=="grocer":
            if entry["total"]>200:
                raise ValueError("Unrelated change at shop")
        elif key.startswith("game"):
            region=at_height(cam,plots[0 if "Car" in key else 1]["gate"])
            local=delta[region]
            entry.update(area=int(local.size),local=int((local>22).sum()))
            if entry["local"]<max(160,local.size*.005):
                raise ValueError("Review ground coverage at "+key)
        elif entry["total"]<2400:
            raise ValueError("Check viewing angle at "+key)
        if key=="steps":
            first=images
        if key=="repeat":
            entry["return_mean"]=[round(float(np.abs(a-b).max(2).mean()),4)
                                  for a,b in zip(first,images,strict=True)]
            if max(entry["return_mean"])>4:
                raise ValueError("Return view shifted")
        print(key,entry,flush=True)
    (WORK/"comparison.json").write_text(json.dumps(stats,indent=1))
    return pairs


if __name__=="__main__":
    from gallery import valid
    check(valid)
