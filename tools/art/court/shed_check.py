"""Reconcile plot selection, imported materials and paired Battle evidence."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_snapshot import ROOT,CORE,FIELD,digest
from field_check import read,signature
from field_kit import stable_hash
from home_check import POSES as HOMES,check_camera
from grove_check import counts,ERROR,shot as grove_view
from shed_kit import address
from shed_project import WORK,COPY,MODELS,FIRST,FOLDER,BUILD,verify

FRONT=("south","north","mill","allotment","potting")
DETAIL=FRONT+tuple(k+"Back" for k in FRONT)+("southNear","northNear","side","other")
POSES=DETAIL+("eastw3","byCottage","strip")+HOMES[:-2]+("southSun","northSun","pottingSun",
      "byCottageSun","cottageSun","barnSun")
PLOTS=("shed_plot_w3","village_shed_3","shed_plot_w1","village_shed_1","village_shed_2")


def shot(root,key,control=False):
    stage="Control" if control else "Sheds"
    return root/"Sheds"/("Control" if control else "")/f"{stage}_{POSES.index(key)+1:02}_{key}.png"


def latest(root,key):
    return shot(root,key) if key in POSES else grove_view(root,key)


def choices(game,seed):
    plan={}
    for f in game["features"]:
        if f.get("asset")!="garden_shed":
            continue
        slot=stable_hash(f["id"],seed)%len(MODELS)
        x,y=np.mean(f["polygon"],axis=0).tolist()
        v=address(x,y)
        selection=("Rack" if v>=.5 else "Stack") if slot in (0,2) else None
        plan[f["id"]]=(slot,round(v,3),selection)
    return plan


def model(name,spec,actual):
    materials=[]
    for slot in spec["slots"]:
        leaf="M_Court_Shed"+slot if slot in ("Rack","Stack","Gap") else "MI_"+name+"_"+slot
        materials.append(f"/Game/Bench/Field/Sheds/{leaf}.{leaf}")
    if (actual["asset"]!="/Game/Environment/Dressing/Meshes/"+name+"."+name or actual["nanite"]
        or spec["pivot_m"]!=[0,0,0] or spec["front"]!="-Y" or spec["asset"]!="garden_shed"
        or spec["variant"]!=MODELS.index(name) or actual["slots"]!=spec["slots"]
        or actual["materials"]!=materials or actual["triangles"]!=spec["triangles"]
        or set(spec["slots"])&{"Rack","Stack"}!=({"Rack","Stack"} if spec["variant"] in (0,2) else set())):
        raise ValueError("Incorrect garden shed "+name)
    lo,hi=np.array(spec["bounds"])*100
    if np.abs([lo[:2],hi[:2]]).max()>130 or lo[2]>0 or not 220<hi[2]<320:
        raise ValueError("Plot fit "+name)
    np.testing.assert_allclose([actual["min_cm"],actual["max_cm"]],
       [[lo[0],-hi[1],lo[2]],[hi[0],-lo[1],hi[2]]],atol=.1,rtol=0)


def bindings():
    sources=read(WORK/"sources.json")
    required={"shed_kit.py","export_sheds.py","import_sheds.py","sheds.json","bindings.json"}
    if (not required<={Path(k).name for k in sources}
        or signature(WORK,"","capture")!=digest(WORK/"sources.json")
        or digest(WORK/"Stock"/Path(FIRST).name)!=read(WORK/"copy.json")[FIRST][0]):
        raise ValueError("Check garden shed import and stock")
    for src,sha in sources.items():
        if digest(Path(src))!=sha:
            raise ValueError("Changed "+src)
    text=(WORK/"Import.log").read_text(errors="replace")
    if "Imported garden sheds" not in text or re.search(ERROR,text):
        raise ValueError("Check shed import log")
    report=read(WORK/"bindings.json")
    for name in MODELS:
        if str(COPY/FOLDER/(name+".uasset")) not in sources:
            raise ValueError("Missing shed "+name)
        model(name,read(BUILD/(name+".json")),report[name])


def repeat(root,valid):
    work=root/"Sheds"
    folder=work/"Repeat"
    if signature(folder,"","capture")!=digest(work/"sources.json"):
        raise ValueError("Mismatched garden replay")
    result={}
    for i,key in enumerate(reversed(FRONT),1):
        check_camera(read(work/(key+".json")),read(folder/(key+".json")),key)
        path=folder/f"Repeat_{i:02}_{key}.png"
        if valid:
            valid(path,(1920,1080))
        if path.stat().st_mtime_ns<shot(root,key).stat().st_mtime_ns:
            raise ValueError("Refresh replay "+key)
        def subject(path):
            with Image.open(path) as img:
                return np.array(img.convert("RGB"),np.int16)[250:830,668:1240]
        # Allow temporal sampling, quantization and a moving branch behind the shed.
        delta=np.max(np.abs(subject(path)-subject(shot(root,key))),axis=2)
        changed=(delta>15).mean()
        result[key]=(round(float(delta.mean()),3),round(float(changed),5))
        if delta.mean()>4 or changed>.06:
            raise ValueError("Inspect repeat "+str(result))
    print("PASS garden appearance after reload",result)


def check(root=FIELD,valid=None):
    verify()
    bindings()
    features=read(ROOT/CORE[4])
    buildings={f["id"] for f in features["features"] if f["type"]=="building"}
    plan=choices(features,read(ROOT/CORE[5])["seed"])
    if set(plan)!=set(PLOTS) or [plan[k] for k in PLOTS]!=[
            (0,.547,"Rack"),(0,.316,"Stack"),(2,.017,"Stack"),(2,.738,"Rack"),(1,.072,None)]:
        raise ValueError("Check repeated shed assignments "+str(plan))
    work=root/"Sheds"
    hashes=read(work/"runtime.json")["signatures"]
    populations=[]
    for stage,folder in (("Control",work/"Control"),("Sheds",work),("Repeat",work/"Repeat")):
        populations.append(counts((folder/(stage+".log")).read_text(errors="replace"),buildings,
                                  overcast_only=stage=="Repeat"))
        for label,k in (("runtime",CORE[3]),("game",CORE[-1])):
            if signature(folder,"",label)!=hashes[k]:
                raise ValueError("Runtime changed at "+stage)
    if not populations[0]==populations[1]==populations[2]:
        raise ValueError("Dressing populations changed")
    repeat(root,valid)
    result={}
    for key in POSES:
        cam=read(work/(key+".json"))
        check_camera(cam,read(work/"Control"/(key+".json")),key)
        if key in HOMES or key in ("eastw3","strip","byCottage","byCottageSun"):
            folder=root/"Grove"/("Pair" if key=="eastw3" else "")
            check_camera(cam,read(folder/(key+".json")),key)
        if key.endswith("Sun"):
            shade=read(work/(key[:-3]+".json"))
            check_camera(dict(shade,light_preset="lowsun",ev100=12.45),cam,key)
        pair=[]
        for control in (True,False):
            path=shot(root,key,control)
            if not control and path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Stale shed image "+key)
            if valid:
                valid(path,(1920,1080))
            if key in DETAIL or key in ("southSun","northSun","pottingSun"):
                with Image.open(path) as img:
                    pair.append(np.array(img.convert("RGB"),np.int16))
        if pair:
            delta=np.max(np.abs(pair[0]-pair[1]),axis=2)
            result[key]=int((delta[160:940,510:1410]>22).sum())
            if result[key]<40000:
                raise ValueError("Inspect shed visibility "+key)
    print("PASS 38 matched garden views, five plots",plan,result)
    return result


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
