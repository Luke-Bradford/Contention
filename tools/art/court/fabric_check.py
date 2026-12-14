"""Three matched private Battle runs. Separate character art tests from the active squad."""
import json,re
import numpy as np
from PIL import Image
from fabric_project import WORK,HERE,MODES,BASE,ASSET,CLOTH,DEST,check as project,read,digest
from fabric_cut import STAGE,cut
from field_check import signature
from rose_battle import match
from field_snapshot import CORE

ROOT=WORK/"Shots"
POSES=("group","weave","sleeve","flank","boots","returnView","street","near","middle","away","game40","game90","game150",
       "squad","detail","kneel","field40","field150","groupSun","flankSun","sleeveSun","fieldSun",
       "game40Sun","tint40Sun")
ISSUES=r": Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying|FPackageName: Skipped package /Game/|[Uu]nrecognized command|LightRig: (ignoring|unknown key|the level lacks)"


def frame(mode,key):
    return ROOT/mode/f"{mode}_{POSES.index(key)+1:02}_{key}.png"


def reference(key):
    return re.sub("^(tint|field)(?=[0-9])","game",key)


def verify_cast(record,mode):
    if record["mode"]!=mode or len(record["actors"])!=3:
        raise ValueError("Check staged figures")
    default=record["model"]["slots"]["Kit"]
    for actor,(name,x,y,yaw,phase) in zip(record["actors"],STAGE,strict=True):
        expected=None if mode=="Control" else list(cut(name if mode=="Dyed" else STAGE[0][0]))
        material=default
        if mode=="Dyed" and name!=STAGE[0][0]:
            tag="MI_Fabric_"+name.replace("/","_")
            material="/Game/"+DEST.removeprefix("Content/")+"/"+tag+"."+tag
            if DEST+"/"+tag+".uasset" not in record["files"]:
                raise ValueError("Missing instance "+name)
        if (actor["person"]!=name or actor["cut"]!=expected or actor["pose"]!=[x*100,-y*100,10.]
            or actor["phase"]!=phase or actor["yaw"]!=yaw or actor["material"]!=material):
            raise ValueError("Check appearance or pose "+name)
    return [(a["time"],record["clip"]) for a in record["actors"]]


def check_run(mode,full):
    project(mode,full=full)
    trial=WORK/mode/"Trial"
    folder=ROOT/mode
    record=read(WORK/mode/"record.json")
    report=verify_cast(record,mode)
    for name,path in (("report",WORK/mode/"record.json"),("script",HERE/"fabric.ps1"),("runtime",trial/CORE[3])):
        if signature(ROOT,mode,name)!=digest(path):
            raise ValueError("Check "+name+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    if (re.search(ISSUES,logs+imp) or "Verified private Fabric "+mode not in imp or
        "Battle view done:" not in logs or "LogExit: Exiting." not in logs or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs or
        any(f"Battle view: faction {k} drawn with 4 soldier model variant(s)" not in logs for k in ("adc","edp")) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.SoldierTint (\d+)",logs)!=["0","1"] or
        logs.count("taken with size: 1920 x 1080")!=len(POSES) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(POSES)):
        raise ValueError("Inspect fabric logs for "+mode)
    return report


def difference(a,b):
    delta=np.abs(a-b).max(2)
    return dict(mean=round(float(delta.mean()),4),above22=int((delta>22).sum()))


def check_changes(results):
    for key in ("group","returnView"):
        row=results[key]
        counts=[row[n]["above22"] for n in ("first","centre","right")]
        # The first person keeps the default garment. The other two should
        # move well beyond the difference from temporal reconstruction.
        if min(counts[1:])<max(5000,counts[0]*2):
            raise ValueError("Check cloth on each person "+str(counts))
        if row["material"]["above22"]<50000:
            raise ValueError("Check original and revised cloth")
    if max(d["mean"] for d in results["returnView"]["returns"].values())>10.:
        raise ValueError("Unstable repeat view")
    if min(results[k]["material"]["above22"] for k in ("boots","sleeve","flank","groupSun"))<8000:
        raise ValueError("Inspect clothing details")


def collect(key,valid):
    files={}
    pixels={}
    target=read(ROOT/"Control"/(key+".json"))
    for mode in MODES:
        file=frame(mode,key)
        p=file.parent/(key+".json")
        if not (file.stat().st_mtime_ns>=p.stat().st_mtime_ns>=(WORK/mode/"record.json").stat().st_mtime_ns):
            raise ValueError("Stale view "+str(file))
        match(reference(key),read(p),target,{})
        valid(file,(1920,1080))
        with Image.open(file) as image:
            pixels[mode]=np.asarray(image,dtype=np.int16)[:,:,:3]
        files[mode]=file
    return files,pixels


def check(valid,full=True):
    casts=[check_run(mode,full) for mode in MODES]
    if not casts[0]==casts[1]==casts[2]:
        raise ValueError("Mismatched animation")
    groups={}
    stats={}
    for key in POSES:
        files,pixels=collect(key,valid)
        groups[key]=files
        row=stats[key]=dict(material=difference(pixels["Dyed"],pixels["Control"]),
                            individual=difference(pixels["Dyed"],pixels["Repeat"]))
        if key in ("group","returnView"):
            if key=="group":
                original=pixels
            for name,left,right in (("first",233,620),("centre",750,1180),("right",1340,1760)):
                region=np.s_[180:980,left:right]
                row[name]=difference(pixels["Dyed"][region],pixels["Repeat"][region])
        if key=="returnView":
            match("group",read(ROOT/"Control"/"group.json"),read(ROOT/"Control"/"returnView.json"),{})
            row["returns"]={mode:difference(original[mode],pixels[mode]) for mode in MODES}
        print(key,row,flush=True)
    (WORK/"comparison.json").write_text(json.dumps(stats,indent=1))
    check_changes(stats)
    return groups


if __name__=="__main__":
    from gallery import valid
    check(valid)
