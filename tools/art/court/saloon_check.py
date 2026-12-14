"""Compare the four actual Brodek saloons from paired Battle cameras."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_snapshot import ROOT,CORE,FIELD,digest
from field_kit import stable_hash
from field_check import read,signature
from home_check import check_camera
from grove_check import counts,ERROR
from saloon_project import STATES,WORK,COPY,BUILD,asset,verify
from shed_kit import address

FRONT=("street","drive","farm","wreck")
DETAIL=FRONT+tuple(k+"Rear" for k in FRONT)+("flank","shell","farmSide","driveSide","front","rear",
      "rim","seat","inside","grille","lane","path")
HIGH=tuple(f"{name}{h}" for name in ("village","south") for h in (40,90,150))
POSES=DETAIL+HIGH+("streetSun","wreckSun","driveSun","farmSun")


def shot(root,key,control=False):
    prefix="Control" if control else "Saloon"
    return root/"Saloon"/("Control" if control else "")/f"{prefix}_{POSES.index(key)+1:02}_{key}.png"


def choices(game,seed):
    # The existing civil fleet lookup accepts 2.0 m below to 0.6 m above
    # the long side. Check the complete 4 m cohort, including the unchanged MPV.
    result={}
    for feature in game["features"]:
        if feature.get("asset") not in ("car_burnt","car_parked"):
            continue
        p=np.asarray(feature["polygon"])
        size=np.ptp(p,axis=0)
        if sorted(size)!=[2,4]:
            raise ValueError("Recheck car fit")
        x,y=(p.min(axis=0)+size/2).tolist()
        value=stable_hash(feature["id"],seed)
        body=("saloon","hatch","mpv")[value%3]
        state=feature.get("state","parked")
        result[feature["id"]]=(body,state,x,y,round(address(x,y),3))
    return result


def model(spec,actual,state):
    key="SM_saloon_"+state
    slots=["Coachwork","Details"]+(["Windows","Rack"] if state=="parked" else [])
    prefix="/Game/"+asset(state).removeprefix("Content/").removesuffix(".uasset")
    materials=[f"/Game/Bench/Field/Saloon/M_{key}_{k}.M_{key}_{k}" for k in slots]
    if (spec["front"]!="+X" or spec["units"]!="metres" or spec["state"]!=state or spec["name"]!=key
        or actual["asset"]!=prefix+"."+key or actual["nanite"] or actual["materials"]!=materials
        or actual["slots"]!=slots or spec["slots"]!=slots or spec["pivot_m"]!=[0,0,0]
        or actual["triangles"]!=spec["triangles"] or not 12000<=spec["triangles"]<=25000):
        raise ValueError("Vehicle identity or topology drift "+key)
    lo,hi=np.array(spec["bounds"])*100
    np.testing.assert_allclose([actual["min_cm"],actual["max_cm"]],
           [[lo[0],-hi[1],lo[2]],[hi[0],-lo[1],hi[2]]],atol=.1,rtol=0)
    if max(-lo[0],hi[0])>230 or max(-lo[1],hi[1])>130 or abs(lo[2])>1.1:
        raise ValueError("Car outside its plot "+key)


def bindings():
    sources=read(WORK/"sources.json")
    names={Path(k).name for k in sources}
    if (signature(WORK,"","capture")!=digest(WORK/"sources.json")
        or not {"import_saloons.py","export_saloons.py","saloon_kit.py","bindings.json","saloons.json"}<=names):
        raise ValueError("Stale car import")
    for k,sha in sources.items():
        if digest(Path(k))!=sha:
            raise ValueError("Changed car source "+k)
    log=(WORK/"Import.log").read_text(errors="replace")
    if re.search(ERROR,log) or "Imported civilian saloons" not in log:
        raise ValueError("Inspect car import")
    report=read(WORK/"bindings.json")
    initial=read(WORK/"copy.json")
    for state in STATES:
        key="SM_saloon_"+state
        path=COPY/asset(state)
        if str(path) not in sources or digest(WORK/"Stock"/path.name)!=initial[asset(state)][0]:
            raise ValueError("Unverified original or new package "+key)
        model(read(BUILD/(key+".json")),report[key],state)


def appearance(key,door,rack_pixels):
    # The same front quarter and screen size under both lighting presets.
    # Sample the broad sheet metal below the trim and the gap above the roof.
    r,g,b=door
    if key=="farm":
        ok=g-r>7 and rack_pixels>9000
    elif key=="street":
        ok=min(r,g)>103 and min(r,g)-b>10 and rack_pixels<750
    elif key=="drive":
        ok=r-g>16 and rack_pixels<750
    elif key=="wreck":
        ok=max(door)<88 and rack_pixels<750
    else:
        raise ValueError(key)
    if not ok:
        raise ValueError(f"Inspect {key} paint, roof or camera {door}, {rack_pixels}")


def check(root=FIELD,valid=None):
    verify()
    bindings()
    game=read(ROOT/CORE[4])
    plan=choices(game,read(ROOT/CORE[5])["seed"])
    if plan!={"farm_car":("saloon","parked",201,402,.92),"village_car_burnt":("saloon","husk",521,458,.03),
              "village_car_street":("saloon","parked",521,486,.379),
              "village_car_drive":("saloon","parked",502,477,.816),
              "village_car_yard":("mpv","parked",567,568,round(address(567,568),3))}:
        raise ValueError("Civil fleet selection changed "+str(plan))
    buildings={f["id"] for f in game["features"] if f["type"]=="building"}
    work=root/"Saloon"
    runtime=read(work/"runtime.json")["signatures"]
    populations=[]
    for stage,folder in (("Control",work/"Control"),("Saloon",work)):
        populations.append(counts((folder/(stage+".log")).read_text(errors="replace"),buildings))
        for label,k in (("runtime",CORE[3]),("game",CORE[-1])):
            if signature(folder,"",label)!=runtime[k]:
                raise ValueError("Runtime changed "+stage)
    if populations[0]!=populations[1]:
        raise ValueError("Dressing counts changed")
    results={}
    for key in POSES:
        cam=read(work/(key+".json"))
        # Both game-height poses share the barn's yaw, ground and pitch.
        preset="barn"+re.search(r"\d+$",key).group() if key in HIGH else key
        check_camera(cam,read(work/"Control"/(key+".json")),preset)
        if key.endswith("Sun"):
            under_cloud=read(work/(key[:-3]+".json"))
            check_camera(dict(under_cloud,light_preset="lowsun",ev100=12.45),cam,key)
        pair=[]
        for stock in (True,False):
            path=shot(root,key,stock)
            if not stock and path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Stale capture "+key)
            if valid:
                valid(path,(1920,1080))
            with Image.open(path) as img:
                pair.append(np.array(img.convert("RGB"),np.int16))
        roi=np.max(np.abs(pair[0]-pair[1]),axis=2)
        address_key=key.removesuffix("Sun")
        if address_key in FRONT:
            appearance(address_key,np.median(pair[1][582:632,1021:1139],axis=(0,1)),
                       int((roi[268:328,785:1230]>18).sum()))
        subject=roi[455:625,851:1069] if key in HIGH else roi[315:810,384:1536]
        results[key]=int((subject>18).sum())
        if results[key]<(190 if key in HIGH else 14000):
            raise ValueError("Review car visibility "+str(results))
    print("PASS 30 matched car views",results)
    return results


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
