"""Verify the visible EDP role and the UV subset from two in-engine diagnostic frames."""
import json,re
import numpy as np
from twill_project import WORK,PICK,HERE,digest,verify,read
from wardrobe_check import assignment,signature,BAD,EARLY
from patina_check import photo
from sleeve_check import early_camera

CLOSE="310 952 2.4 -5.6 9.3 12"
CROPS={"Cloud":np.s_[380:540,1270:1420],"Close":np.s_[310:720,760:1130]}
STILLS=WORK/"Stills"


def poses(take):
    data=EARLY.copy()
    if take.startswith("Close"):data["edpPass"]=CLOSE
    if take not in ("Cloud","Uniform","Repeat"):
        data={k:v for k,v in data.items() if k.startswith("edp")}
    return data


def select_mask(crop,index):
    rgb=crop.astype(np.int16)
    channel=rgb[:,:,index]
    other=np.delete(rgb,index,axis=2).max(axis=2)
    return (channel>204)&(channel-other>112)


def pick(img,take):
    counts=[int(select_mask(img[CROPS[take]],i).sum()) for i in range(3)]
    high,second=sorted(counts,reverse=True)[:2]
    if high<{"Cloud":3500,"Close":30000}[take] or high<10*second:
        raise ValueError(("Ambiguous pack area",counts))
    return counts.index(high)+1,counts


def check_log(mode,take):
    folder=STILLS/take
    trial=WORK/mode/"Trial"
    receipt=WORK/mode/"bindings.json"
    for k,p in (("script",HERE/"twill.ps1"),("report",receipt),("views",HERE/"wardrobe_views.json"),
                ("sky",HERE/"daylight.json"),("runtime",trial/"Binaries/Win64/UnrealEditor-Contention.dll")):
        if signature(folder,mode,k)!=digest(p):raise ValueError(("Changed run",mode,take,k))
    path=folder/mode/(mode+".log")
    text=path.read_text(encoding="utf-8-sig")
    if (re.search(BAD,text) or "usage: Contention." in text or "-UseFixedTimeStep" not in text or
        "-FPS=30" not in text or "Battle view done:" not in text or "LogExit: Exiting." not in text or
        text.count("taken with size: 1920 x 1080")!=len(poses(take))):
        raise ValueError(path)
    if mode!="Reference":
        log=(WORK/mode/"Import.log").read_text(encoding="utf-8-sig")
        if "Verified EDP material slots and source textures" not in log or re.search(BAD,log):raise ValueError(mode)
    return assignment(text,"Uniform" if take=="Uniform" else "Personal")


def main():
    verify("Trace")
    role=None
    diagnostics={}
    paths=[HERE/"twill_trace.py",HERE/"twill_survey.py",WORK/"survey.json",WORK/"Trace/bindings.json"]
    for take in ("Cloud","Close"):
        roster=check_log("Trace",take)
        folder=STILLS/take/"Trace"
        frame=folder/"Trace_07_edpPass.png"
        pose=folder/"edpPass.json"
        early_camera("edpPass",read(pose),read(pose),poses(take))
        paths.extend([frame,pose,folder/"Trace.log"])
        idx,counts=pick(photo((frame,None)),take)
        if role is not None and role!=idx:raise ValueError("Inconsistent foreground model")
        role=idx
        diagnostics[take]=counts
    if role!=1:raise ValueError("Resurvey source geometry before continuing")
    survey=read(WORK/"survey.json")
    if [len(v["groups"]) for v in survey]!=[3,3,2]:raise ValueError("Recheck pack and pocket")
    from pathlib import Path
    for row in survey:
        path=Path(row["file"])
        if digest(path)!=row["digest"]:raise ValueError("Changed FBX")
        for group in row["groups"]:
            (a,b),(c,d)=group["uv"]
            if not (.6875<a<b<.75 and .5<c<d<.75):raise ValueError(group)
    record=dict(role=role,diagnostic=diagnostics,roster=roster,files={str(p):digest(p) for p in paths})
    PICK.write_text(json.dumps(record,indent=1))
    print("Verified foreground role",role,diagnostics)


if __name__=="__main__":main()
