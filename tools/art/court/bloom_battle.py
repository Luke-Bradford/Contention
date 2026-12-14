"""Measure the window change by address, including game cameras, negative control and repeat."""
from pathlib import Path
from itertools import product
import json
import numpy as np
from PIL import Image
from bloom_project import WORK,CONTROL,TRIAL,HERE,GABLE,HIP,BUILD,verify,read,digest
from bloom_form import transform,FITS
from linden_density import project
from rose_battle import check_run,match,frame
from field_check import signature

POSES=("game150","game90","game40","game150Car","game90Car","game40Car","front","porch","tin","sills",
       "ivy","grass","west","entry","face","side","north","grocer","repeat","frontSun","faceSun","sillsSun",
       "game40Sun","game40CarSun")
FOCUS={"ivy":(GABLE,39),"grass":(GABLE,40),"tin":(GABLE,50),"porch":(GABLE,51),
       "face":(HIP,67),"side":(HIP,4),"west":(HIP,68),"sills":(GABLE,39),"north":(HIP,67),"repeat":(HIP,67)}


def bounds(info,code,camera):
    window=info["planting"][str(code)]
    anchor=np.array(window["centre"])+[*info["centroid_map_m"],0.]
    corners=[project(camera,transform(anchor,window["normal"],p))
        for p in product((-.59,.59),(-.165,.453),(-.31,.73))]
    w,h=camera["output_size"]
    x,y=np.maximum(0,np.floor(np.min(corners,axis=0))).astype(int)
    r,b=np.minimum([w,h],np.ceil(np.max(corners,axis=0))).astype(int)
    if r<=x or b<=y:
        raise ValueError("Offscreen window "+str(code))
    return np.s_[y:b,x:r]


def photos(key,valid):
    cameras=[WORK/mode/(key+".json") for mode in ("Bloom","Control")]
    revised,original=map(read,cameras)
    match(key.replace("Car",""),revised,original,{})
    if key.startswith("game"):
        ref="Rose" if "Car" in key else "Linden"
        pose=key.replace("Car","")
        match(pose,revised,read(WORK.parent/ref/ref/(pose+".json")),{})
    if key=="repeat":
        for file in cameras:
            match("face",read(file),read(file.with_name("face.json")),{})
    paths=tuple(frame(key,k,WORK,"Bloom",POSES) for k in (False,True))
    images=[]
    for p,c in zip(paths,cameras,strict=True):
        if (p.stat().st_mtime_ns<c.stat().st_mtime_ns or
            c==cameras[0] and c.stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns):
            raise ValueError("Outdated shot "+p.name)
        valid(p,(1920,1080))
        with Image.open(p) as im:
            images.append(np.asarray(im,dtype=np.int16)[:,:,:3])
    return paths,images,revised


def check(valid):
    verify(full=True)
    if signature(WORK,"","packages")!=digest(WORK/"packages.json"):
        raise ValueError("Check assembly import")
    for key,project in (("Bloom",TRIAL),("Control",CONTROL)):
        check_run(key,project,WORK,HERE/"bloom.ps1",mesh=HIP,additional=(GABLE,),poses=POSES)
    assets={k:read(BUILD/(Path(k).stem+".json")) for k in (GABLE,HIP)}
    for k,a in assets.items():
        if {int(i):p["style"] for i,p in a["planting"].items()}!=FITS[a["building_id"]]:
            raise ValueError("Check missing attachments on "+k)
    result={}
    stats={}
    for key in POSES:
        frames,images,camera=photos(key,valid)
        result[key]=frames
        delta=np.abs(images[0]-images[1]).max(axis=2)
        entry=stats[key]=dict(total=int((delta>22).sum()))
        if key=="grocer" and entry["total"]>200:
            raise ValueError("Excess change at the grocer")
        if key.startswith("game"):
            subject=GABLE if "Car" in key else HIP
            info=assets[subject]
            entry["openings"]={}
            for code in info["planting"]:
                region=bounds(info,code,camera)
                entry["openings"][code]=int((delta[region]>22).sum())
        if key.removesuffix("Sun") in FOCUS:
            subject,code=FOCUS[key.removesuffix("Sun")]
            region=bounds(assets[subject],code,camera)
            area=delta[region]
            entry.update(code=code,local=int((area>22).sum()),area=int(area.size))
            if entry["local"]<max(100,area.size*.01):
                raise ValueError("Review visibility at "+key)
            if key=="face":
                front=[im[region].copy() for im in images]
            if key=="repeat":
                entry["return_mean"]=[round(float(np.abs(a-b[region]).max(2).mean()),4)
                                      for a,b in zip(front,images,strict=True)]
                if max(entry["return_mean"])>4:
                    raise ValueError("Return to window changed")
        print(key,entry,flush=True)
    (WORK/"comparison.json").write_text(json.dumps(stats,indent=1))
    return result


if __name__=="__main__":
    from gallery import valid
    check(valid)
