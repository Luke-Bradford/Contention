"""Verify the matched clothing study and three real role-based slice runs."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_check import signature
from field_snapshot import CORE,FIELD,digest
from home_check import check_camera
from kit_check import changed
from loads_project import (ASSET,BUILD,COPY,WORK,MODES,SCRIPTS,read,kit,
                           check as check_project)
from loads_cloth import CHOICES,NAMES,make
from loads_catalog import catalogue
from verge_check import ERROR

POSES=("squad","kneel","detail","group","step","roll","cover","flank","street",
       "groupSun","flankSun","game40","game150")
INVALID=ERROR+r"|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/"


def shot(root,mode,key):
    return root/"Loads"/mode/f"{mode}_{POSES.index(key)+1:02}_{key}.png"


def check_model(report,mode,stock):
    person=mode.lower()
    if report["mode"]!=mode or person not in report["bindings"]:
        raise ValueError("Missing live role")
    models=report["bindings"]
    expected={"plain"} if mode=="Plain" else set(CHOICES)
    if set(models)!=expected or models[person]["mesh"]!=stock["mesh"]:
        raise ValueError("Role did not use the requested load")
    for name,obj in models.items():
        mat=stock["slots"]["Kit"] if name=="plain" else f"/Game/Bench/Field/Loads/M_ADC_{name}.M_ADC_{name}"
        path="Content/"+obj["mesh"].split(".")[0].removeprefix("/Game/")+".uasset"
        if obj!=dict(stock,mesh=obj["mesh"],slots=dict(stock["slots"],Kit=mat)) or path not in report["files"]:
            raise ValueError("Unbound mesh, face, LOD or clothing material "+name)
        for p in (mat,f"/Game/Bench/Field/Loads/T_{name}_Surface"):
            if name!="plain" and "Content/"+p.split(".")[0].removeprefix("/Game/")+".uasset" not in report["files"]:
                raise ValueError("Missing fabric or texture")
    if len(report["actors"])!=3:
        raise ValueError("Incomplete comparison")
    for i,(actor,name) in enumerate(zip(report["actors"],("roll","cover","plain"))):
        key=name if mode!="Plain" else "plain"
        if (actor["id"]!=f"adc/{i}" or actor["motion"]!=(mode=="Cover") or actor["load"]!=key
            or actor["asset"]!=models[key]["mesh"] or actor["clip"]!="/Game/Units/Soldiers/Anims_adc_0/A_Walk.A_Walk"):
            raise ValueError("Actor, clip or asset changed")
    return [(row["origin"],row["yaw"],row["phase"]) for row in report["actors"]]


def check_build():
    check_project()
    if catalogue()!=read(WORK/"catalogue.json"):
        raise ValueError("Rebuild the clothing catalogue")
    source=read(BUILD/"verified.json")
    for p,value in source.items():
        if digest(Path(p))!=value:
            raise ValueError("Rebuild clothing "+p)
    rigged=read(BUILD/"rigged.json")
    bakes=read(BUILD/"bakes.json")
    if rigged["choices"]!=CHOICES:
        raise ValueError("Changed load selection")
    for name in NAMES:
        info=bakes["info"][name]
        if info["source"]<info["target"]*50 or min(info["deviation"])<.015:
            raise ValueError("Unexpected surface bake")
        entries=rigged["meshes"][name]
        if len(entries)!=3:
            raise ValueError("Missing distance mesh")
        for i,row in enumerate(entries):
            m=make(name,i)
            if (row["lod"]!=i or row["added"]!=dict(m.triangles)
                or row["retained"]+len(m.faces)!=row["triangles"] or row["joined"]<3
                or row["triangles"]>(30000,5800,1600)[i] or str(BUILD/row["fbx"]) not in source):
                raise ValueError("Wrong export "+name)
    for rel,sha in read(WORK/"active.json")["files"].items():
        if digest(COPY/rel)!=sha:
            raise ValueError("Trial changed "+rel)
    return source


def sessions(root,inputs):
    runtime=read(WORK/"runtime.json")["signatures"][CORE[3]]
    stock=read(kit.WORK/"bindings.json")
    positions=[]
    hashes=[]
    for mode in MODES:
        folder=root/"Loads"/mode
        report=read(folder/"report.json")
        if (signature(folder,"","report")!=digest(folder/"report.json")
            or signature(folder,"","runtime")!=runtime
            or signature(folder,"","script")!=digest(SCRIPTS/"loads.ps1")
            or not inputs.items()<=report["inputs"].items()):
            raise ValueError("Stale evidence "+mode)
        for p in (SCRIPTS/"import_loads.py",WORK/"runtime.json",BUILD/"verified.json"):
            if report["inputs"][str(p)]!=digest(p):
                raise ValueError("Changed capture input "+str(p))
        positions.append(check_model(report,mode,stock))
        hashes.append(report["files"][ASSET])
        log=(folder/(mode+".log")).read_text(errors="replace")
        ingest=(folder/"Import.log").read_text(errors="replace")
        if (re.search(INVALID,log+ingest) or "Prepared private clothing comparison "+mode not in ingest
            or log.count("taken with size: 1920 x 1080")!=len(POSES)
            or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log
            or "faction adc drawn with 4 soldier model variant(s)" not in log
            or "Battle view done:" not in log or "look-dev lineup" in log
            or "r.SkeletalMeshLODBias -" in log or "r.AllowOcclusionQueries 0" in log):
            raise ValueError("Inspect import and game logs "+mode)
    if (len(set(hashes))!=3 or hashes[0]!=read(WORK/"copy.json")[ASSET][0]
        or not positions[0]==positions[1]==positions[2]):
        raise ValueError("Mismatched staging or duplicate live run")


# Compare the back of each figure separately. Include the plain pack as
# a negative control and the trouser legs for motion checks.
BAGS=((260,240,505,490),(810,274,990,486),(1430,275,1625,498))
FIGURES=((230,185,615,1020),(781,189,1131,1007),(1370,190,1710,1021))


def areas(a,b,regions):
    return [changed(a,b,box) for box in regions]


def visible(frame):
    # The small team tab above each head survives both lighting setups.
    # This tripwire catches an unloaded actor, not all possible ghosting.
    r,g,b=frame[100:350].astype(np.int16).transpose(2,0,1)
    mask=(b>r+50)&(b>g+16)&(b>130)
    if any(mask[:,x:x+640].sum()<100 for x in (0,640,1280)):
        raise ValueError("Missing figure in the staged group")


def nearby(plain,varied):
    x,y,z=areas(plain,varied,BAGS)
    if min(x,y)<.1 or z>.025 or z*6>min(x,y):
        raise ValueError("Check the two loads and unchanged neighbour "+str((x,y,z)))
    return [x,y,z]


def gait(first,second,running):
    values=areas(first,second,FIGURES)
    if running and min(values)<.06 or not running and max(values)>.02:
        raise ValueError("Check walking clip or camera stability "+str(values))
    return values


def frames(root,pose,valid):
    cameras=[]
    pictures=[]
    for mode in MODES:
        path=shot(root,mode,pose)
        if path.stat().st_mtime_ns<(path.parent/"report.json").stat().st_mtime_ns:
            raise ValueError("Stale screenshot "+str(path))
        if valid:
            valid(path,(1920,1080))
        cameras.append(read(path.parent/(pose+".json")))
        with Image.open(path) as image:
            pictures.append(np.asarray(image.convert("RGB")))
    key=pose.replace("game","barn")
    for cam in cameras[1:]:
        check_camera(cameras[0],cam,key)
    if pose.endswith("Sun"):
        ref=read(root/"Loads"/"Plain"/(pose[:-3]+".json"))
        check_camera(dict(ref,light_preset="lowsun",ev100=12.45),cameras[0],key)
    return pictures


def check(root=FIELD,valid=None):
    sessions(root,check_build())
    results={}
    for pose in POSES:
        views=frames(root,pose,valid)
        if pose in ("group","groupSun"):
            for frame in views:
                visible(frame)
            results[pose]=nearby(*views[:2])
            if pose=="group":
                first=views
        elif pose=="step":
            for start,end,mode in zip(first,views,MODES):
                folder=root/"Loads"/mode
                check_camera(read(folder/"step.json"),read(folder/"group.json"),pose)
                results["step_"+mode]=gait(start,end,mode=="Cover")
        elif pose in ("squad","kneel","detail"):
            changes=[changed(views[0],v,(600,230,1320,930)) for v in views[1:]]
            if min(changes)<.012:
                raise ValueError("Check the actual squad "+str((pose,changes)))
            results[pose]=changes
    print("PASS three loads, fixed walking phases and live squad",results)
    return results


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
