"""Check three matched runs of the same tram street before refreshing the one-page proof."""
from pathlib import Path
from dataclasses import asdict
import json,re
from PIL import Image
import numpy as np
from field_check import signature
from front_project import BUILD,WORK,MODES,COPY,CORE,SCRIPTS,INDEX,LEVEL,DEST,read,digest,check as project
from fronts import PLOTS
from verge_check import ERROR

POSES=("game40","game90","game150","row","corner","shop","flats","avenue","roof","yard","west",
       "east","facade","rowSun","cornerSun","shopSun","flatsSun","avenueSun","door","balcony")
BAD=ERROR+r"|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key)"
PARCELS=DEST+"/Parcels/"
ASSETS="/Game/"+PARCELS.removeprefix("Content/")


def shot(mode,pose):
    return WORK/mode/f"{mode}_{POSES.index(pose)+1:02}_{pose}.png"


def camera(ref,actual,key):
    sun=POSES.index(key)>=POSES.index("rowSun")
    for p in ("eye_world_cm","eye_sim_m","eye_z_m","roll_deg","yaw_deg","pitch_deg","fov_h_deg"):
        np.testing.assert_allclose(ref[p],actual[p],atol=.002,rtol=0)
    for view in (ref,actual):
        if (view["output_size"]!=[1920,1080] or view["screen_percentage"]!=100 or
            view["dynamic_resolution_mode"]!=0 or view["scalability_level"]!=3 or
            view["light_preset"]!=("lowsun" if sun else "overcast") or
            abs(view["ev100"]-(12.1 if sun else 11.96))>.001 or view["frozen"]==key.startswith("game")):
            raise ValueError("Changed lighting or camera "+key)
    if key.startswith("game"):
        h=int(key[4:])
        np.testing.assert_allclose([actual[p] for p in ("eye_z_m","fov_h_deg","pitch_deg","yaw_deg")],
            [h,50,{40:-42.1778,90:-50,150:-52.7817}[h],-104 if h==40 else -110],atol=.002,rtol=0)
    if key.endswith("Sun"):
        a=read(WORK/"Even"/(key[:-3]+".json"))
        camera(a,dict(actual,light_preset="overcast",ev100=11.96),key[:-3])


def identity(before,after):
    # Across both event states the fixed environment and all four properties
    # have the same model, orientation and materials, including the glass layer.
    if any(before[k]!=after[k] for k in ("original","fixed","files","inputs","script")) or len(before["fixed"])<180:
        raise ValueError("Unexpected surrounding street change")
    for mode,info in (("Fronts",before),("Loss",after)):
        original=info["original"]
        target=info["target"]
        if info["mode"]!=mode or target["SM_Works30"]!=original["SM_Works30"]:
            raise ValueError("Control building changed")
        prefix=("Whole" if mode=="Fronts" else "Lost")
        inserts={f"SM_Flat30_{i}_"+prefix for i in (8,17)}
        if set(target)!={"SM_Works30","SM_Front21","SM_Front23","SM_Front37","SM_Display21","SM_Display23",*inserts}:
            raise ValueError("Missing address or insert")
        for key,(asset,transform,materials) in target.items():
            if key in inserts:
                if asset.split(".")[-1]!=key or transform!=target["SM_Works30"][1]:
                    raise ValueError("Wrong insert or position")
            elif target[key]!=before["target"][key]:
                raise ValueError("Street changed during window swap")
            elif key!="SM_Works30":
                plot=PLOTS[int(key[-2:])]
                x,y=plot.centre
                if transform!=[round(x*100,4),round(-y*100,4),0,0,0,0,1,1,1]:
                    raise ValueError("Placement drift "+key)
                paint="M_DisplayFilm" if key.startswith("SM_Display") else f"MI_Front{plot.id}_OchreWash"
                if (asset!=ASSETS+key+"."+key or ASSETS+paint+"."+paint not in materials
                    or PARCELS+key+".uasset" not in info["files"]):
                    raise ValueError("Missing model or finish "+key)
                if key=="SM_Front23" and (ASSETS+"M_LocalPrints.M_LocalPrints" not in materials or any(
                    PARCELS+f"T_StreetPrint{i}.uasset" not in info["files"] for i in range(4))):
                    raise ValueError("Missing village pictures")


def check_sources():
    project()
    originals=read(INDEX)
    for path,sha in read(BUILD/"verified.json").items():
        if digest(Path(path))!=sha:
            raise ValueError("Rebuild "+path)
    assets=read(BUILD/"fronts.json")["assets"]
    for n,p in PLOTS.items():
        row=assets[f"SM_Front{n}"]
        if row["plot"]!=json.loads(json.dumps(asdict(p))) or len(row["glazed"])<{21:73,23:21,37:75}[n]:
            raise ValueError("Opening register changed")
    for mode in MODES:
        root=WORK/mode
        log=(root/(mode+".log")).read_text(errors="replace")
        sha=originals["files"][LEVEL][0]
        if mode!="Even":
            info=read(root/"report.json")
            sha=info["map"]
            if (info["inputs"]!=digest(BUILD/"verified.json") or info["script"]!=digest(SCRIPTS/"import_fronts.py")
                or signature(root,"","report")!=digest(root/"report.json")):
                raise ValueError("Stale import "+mode)
            ingest=(root/"Import.log").read_text(errors="replace")
            if "Checked private street "+mode not in ingest or re.search(BAD,ingest):
                raise ValueError("Check import "+mode)
        if (re.search(BAD,log) or log.count("taken with size: 1920 x 1080")!=len(POSES)
            or "Bringing World /Game/Maps/BenchmarkCourtWorks." not in log or "Battle view done:" not in log
            or signature(root,"","map")!=sha or signature(root,"","script")!=digest(SCRIPTS/"fronts.ps1")
            or signature(root,"","runtime")!=originals["runtime"]["signatures"][CORE[3]]):
            raise ValueError("Review capture "+mode)
    first,last=[read(WORK/k/"report.json") for k in MODES[1:]]
    identity(first,last)
    if digest(COPY/LEVEL)!=last["map"]:
        raise ValueError("Unexpected active map")
    for path,sha in first["files"].items():
        if digest(COPY/path)!=sha:
            raise ValueError("Changed active file "+path)


def delta(a,b):
    return np.max(np.abs(a.astype(np.int16)-b),axis=2)>25


def street(a,b):
    changed=delta(a,b)
    values=[round(float(changed[y:v,x:u].mean()),5) for x,y,u,v in (
        (151,331,488,561),(642,373,824,669),(1033,429,1328,598),(1465,318,1762,575),(424,803,1566,875))]
    if min(values[0],values[1],values[3])<.30 or max(values[2],values[4])>.015:
        raise ValueError("Check the row and unchanged neighbour "+str(values))
    return values


def check(valid=None):
    from gallery import check_windows
    check_sources()
    results={}
    for key in POSES:
        frames=[]
        ref=read(WORK/"Even"/(key+".json"))
        for mode in MODES:
            path=shot(mode,key)
            if valid:
                valid(path,(1920,1080))
            view=path.parent/(key+".json")
            if path.stat().st_mtime_ns<view.stat().st_mtime_ns or (mode!="Even" and
                view.stat().st_mtime_ns<(path.parent/"report.json").stat().st_mtime_ns):
                raise ValueError("Old frame "+str(path))
            camera(ref,read(view),key)
            with Image.open(path) as img:
                frames.append(np.array(img.convert("RGB")))
        a,b,c=frames
        if key in ("row","rowSun"):
            results[key]=street(a,b)
            if delta(b,c).mean()>.003:
                raise ValueError("Unrelated changes across the street")
        if key.startswith("game"):
            results[key]=round(float(delta(a,b).mean()),5)
            if results[key]<.018 or delta(b,c).mean()>.003:
                raise ValueError("Check game view "+key)
        if key=="facade":
            results["windows"]=check_windows(b,c)
    print("PASS three new neighbours, fixed building and two window changes",results)
    return results


if __name__=="__main__":
    from gallery import valid
    check(valid)
