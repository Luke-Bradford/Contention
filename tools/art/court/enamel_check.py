"""Verify isolated game packages, matched parked groups and the same starting unit under orders."""
from pathlib import Path
import json,re,sys
import numpy as np
from PIL import Image
from enamel_project import (WORK,BUILD,MODES,PAINT,MAP,HERE,drive,rim,SOURCES,stage,read,digest)
from fleet_livery import roster
from fleet_check import difference,same_camera,counts,placement,staged
from nose_check import FLEET,FAR,bonnet_samples,parked_frames,check_paint
from rim_check import VIEWS,SCENARIO,model,materials,contrast
from drive_check import stills,changes,inputs,pairs,BAD
import drive_motion as movie

SCRIPT="enamel.ps1"


def verify_inputs(full):
    layers=read(BUILD/"layers.json")
    if (layers["source"]!=digest(HERE/"enamel_mask.py")
        or layers["files"]!=read(BUILD/"faces.json")
        or any(digest(Path(key))!=sha for key,sha in layers["files"].items())):
        raise ValueError("Stale panel bake")
    for mode in MODES:
        stage(mode,full=full)
        if mode in ("Current","Ochre"):
            log=(WORK/mode/"Import.log").read_text(encoding="utf-8-sig")
            expected=("Verified Enamel cab and three finishes" if mode=="Current"
                      else "Verified Ochre cabs and three fixed loads")
            if re.search(BAD,log) or expected not in log:raise ValueError("Check import "+mode)
        if mode!="Current":
            model(SOURCES[mode].name)
    for mode in ("Control","Individual"):
        placement(read(FLEET/mode/"fit.json")["actors"],mode)
    rows=read(FLEET/"Control/fit.json")["actors"]
    control=roster()
    fixed={r["id"]:dict(paint=control["22"]["shade"],soil=control[r["id"]]["film"],
                         pose=r["pose"],cargo=r["cargo"]) for r in rows}
    if fixed!=read(WORK/"Ochre/roster.json"):raise ValueError("Check uniform fleet")
    # Compare all inputs by content. Both altered appearances start from the same cab.
    base=read(WORK/"Tyre/copy.json")
    for mode,allowed in [("Identical",{drive.LEVEL}),("Ochre",{drive.LEVEL})]:
        source=read(WORK/mode/"copy.json")
        if {k for k in set(base)|set(source) if base.get(k,[None])[0]!=source.get(k,[None])[0]}!=allowed:
            raise ValueError("Check parked inputs "+mode)
    for mode in ("Original","Current"):
        inputs(mode,full)


def pixels(data):
    with Image.open(data[0]) as img:return np.asarray(img.convert("RGB"))


def validate_variation(stats):
    for key,(left,centre,right) in stats.items():
        if min(left,right)<=10*max(1,centre):
            raise ValueError(("Variation lost or centre changed",key,left,centre,right))


def observed(new,same,fixed,base):
    # The unaltered cab in the middle controls for GI, shadows and temporal noise.
    affected={}
    coats={}
    swatches={}
    for k in ("group","groupSun",*FAR.values()):
        cam=new[k][1]
        affected[k]=counts(difference(new[k][0],same[k][0]),cam,.83)
        coats[k]=counts(difference(fixed[k][0],same[k][0]),cam,.83)
        swatches[k]=[bonnet_samples(pixels(d[k]),cam) for d in (same,fixed,new)]
    print("Change by vehicle",affected,"Fixed tint",coats,flush=True)
    for key,triplet in swatches.items():
        repeat,wear,mixed=np.array(triplet,dtype=float)
        if (np.abs(np.array([wear[1],mixed[1]])-repeat[1]).max()>3
            or (mixed[0,1]-mixed[0,0])-(repeat[0,1]-repeat[0,0])<10
            or mixed[2,2]-repeat[2,2]<12):
            raise ValueError(("Inspect vehicle colours",key,triplet))
    validate_variation(affected)
    validate_variation(coats)
    levels={}
    for label,data in (("varied",new),("identical",same),("ochre",fixed)):
        if not all(same_camera(data["close0"][1],data[k][1]) for k in ("close1","close2","repeat")):
            raise ValueError("Detail camera drift")
        mid,far,repeat=[round(float(difference(data["close0"][0],data[k][0]).mean()),7)
                        for k in ("close1","close2","repeat")]
        if repeat>.003 or not repeat<mid<far<.45:raise ValueError(("LOD",label,mid,far,repeat))
        levels[label]=[mid,far,repeat]
    wheels={}
    for key in ("hub","hubSun"):
        wheels[key]=[materials(pixels(d[key])) for d in (base,new)]
        contrast(*wheels[key])
    return dict(variation=affected,wear=coats,readings=swatches,detail=levels,wheels=wheels,
                front=check_paint(pixels(new["front"])))


def parked(valid):
    groups={m:parked_frames(WORK,m,valid,SCRIPT,"rim_views.json",VIEWS,SCENARIO) for m in MODES if m!="Current"}
    for k in VIEWS:
        if not all(same_camera(groups["Tyre"][k][1],d[k][1]) for d in groups.values()):
            raise ValueError("Mismatched parking camera "+k)
    result=observed(*(groups[m] for m in ("Tyre","Identical","Ochre","Control")))
    return groups,result


def field(valid):
    old=stills("Original",valid)
    base=stills("Current",valid)
    latest=stills("Current",valid,WORK,SCRIPT)
    changed=changes(old,latest)
    material={}
    for k,(path,cam) in latest.items():
        pairs(cam,base[k][1])
        diff=difference(path,base[k][0])
        n=int(diff.sum())
        if k.startswith("game"):
            outside=n-int(diff[380:650,825:1140].sum())
            if outside>64:raise ValueError("Inspect field "+k)
        material[k]=n
    print("Body and paint",changed,"Paint only",material)
    if min(material[k] for k in ("doors","quarter","cabin","overhead"))<15000:
        raise ValueError("Inspect cab finish")
    return dict(installed=old,current=latest),dict(allChanges=changed,material=material)


def review(valid,full=False):
    verify_inputs(full)
    return check_images(valid,full)


def check_images(valid,save):
    groups,report=parked(valid)
    unit,volume=field(valid)
    data=dict(**report,**volume,images={m:{k:digest(p[0]) for k,p in row.items()}
                                      for m,row in {**groups,**unit}.items()})
    saved=WORK/"stills.json"
    if save:
        print("Wheel regions and detail changes",data["wheels"],data["detail"])
        saved.write_text(json.dumps(data,indent=1))
    elif read(saved)!=data:raise ValueError("Review new stills")
    return groups,unit


def footage():
    stage("Current")
    result=dict(cab=digest(WORK/"Current/model.json"),config=digest(movie.CONFIG),
                processor=digest(HERE/"drive_motion.py"),takes={})
    for view in movie.LABELS:
        take=movie.check(view,WORK,SCRIPT)
        print(view,take["changed"],take["repeatPixels"],flush=True)
        result["takes"][view]=dict(source=take,movie=movie.encode(view,WORK))
    (WORK/"motion.json").write_text(json.dumps(result,indent=1))


if __name__=="__main__":
    from gallery import valid
    if len(sys.argv)==1:review(valid,True)
    elif sys.argv[1:]==["--motion"]:footage()
    else:raise SystemExit("No arguments for stills or --motion")
