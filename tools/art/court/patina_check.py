"""Compare surveyed wall finishes while Battle draws and resets each authored state."""
import re,json
from pathlib import Path
import numpy as np
from PIL import Image
from patina_project import (WORK,HERE,MAP,BUILD,PLANS,HOUSES,MODES,PATHS,read,digest,verify)
from patina_bake import identity
from fall_check import EYES
from rose_battle import match,BAD,signature
from drive_project import SCENARIO

STATIC=WORK/"Stills"
PLAN=HERE/"patina_views.json"
SKY=HERE/"daylight.json"
CFG=read(PLAN)
STAGES={"whole":0,"light":1,"open":2,"partial":3,"ruin":4,"back":2,"reset":-1}
POSES=[k+"_"+v for k,row in CFG["steps"].items() for v in row["poses"]]


def switches(log):
    # Never infer which house appeared from the schedule alone.
    chunks=re.split(r"-ContentionAt [\d.]+ s: Contention.BuildingState (\d+ -?\d+)\r?\n",log)
    if chunks[1::2]!=["7 "+str(n) for n in STAGES.values()]:raise ValueError("Check the state order")
    pattern=r"Map view: building village_house_4 \(house_rendered, 2 floors, state (\d)\): ([^\r\n]+)"
    if re.findall(pattern,chunks[0])!=[("0","run-20 model")]:raise ValueError("Starting model")
    if "Map view: building village_house_5 (house_rendered, 2 floors, state 0): run-20 model" not in chunks[0]:
        raise ValueError("Check second building")
    for (stage,state),segment in zip(STAGES.items(),chunks[2::2],strict=True):
        n=max(0,state)
        target="authored model SM_village_house_4_s"+str(n) if n else "run-20 model"
        if re.findall(pattern,segment)!=([] if stage=="whole" else [(str(n),target)]):
            raise ValueError(("Wrong asset",stage))
        if re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",segment)!=[k for k in POSES if k.startswith(stage+"_")]:
            raise ValueError(("Wrong cameras in state",stage))
        if "Map view: building village_house_4 ruin kit:" in segment:raise ValueError("Unexpected fallback")


def check_camera(key,meta):
    view=key.split("_")[1]
    match(view,meta,meta,targets={})
    name=view.removesuffix("Sun")
    point=[*meta["eye_sim_m"],meta["eye_z_m"]]
    if name.startswith("game"):
        expected=EYES[name]
    else:
        expected=list(map(float,CFG["poses"][name].split()))
        point.extend([meta["pitch_deg"],meta["yaw_deg"],meta["fov_h_deg"]])
    np.testing.assert_allclose(point,expected,atol=.003,rtol=0)
    if abs(meta["roll_deg"])>.001:raise ValueError("Rolled camera")


def frames(mode,valid,folder=STATIC,work=WORK,script="patina.ps1"):
    root=folder/mode
    trial=work/mode/"Trial"
    report=work/mode/"bindings.json"
    for key,path in (("script",HERE/script),("views",PLAN),("sky",SKY),("report",report),
                     ("runtime",trial/"Binaries/Win64/UnrealEditor-Contention.dll")):
        if signature(folder,mode,key)!=digest(path):raise ValueError(key)
    day=read(SKY)
    rig=lambda k:day[k]+" "+day["Village"][k]
    log=(root/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or SCENARIO not in log or "usage: Contention." in log or
        log.count("taken with size: 1920 x 1080")!=len(POSES) or "-UseFixedTimeStep" not in log or
        "-FPS=30" not in log or "Battle view done:" not in log or "LogExit: Exiting." not in log or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",log)!=
        ["overcast",rig("cloud"),rig("sun"),rig("cloud"),rig("sun"),rig("cloud")]):
        raise ValueError("Check private Battle "+mode)
    switches(log)
    result={}
    for i,pose in enumerate(POSES,1):
        meta=root/(pose+".json")
        p=root/f"{mode}_{i:02}_{pose}.png"
        if not report.stat().st_mtime_ns<meta.stat().st_mtime_ns<=p.stat().st_mtime_ns:
            raise ValueError("Stale "+pose)
        valid(p,(1920,1080))
        c=read(meta)
        check_camera(pose,c)
        result[pose]=(p,c)
    return result


def check_sources(full):
    base=None
    for mode in MODES:
        verify(mode,full=full)
        manifest={k:v[0] for k,v in read(WORK/mode/"copy.json").items()}
        if base and base!=manifest:raise ValueError("Check inputs")
        base=manifest
        doc=read(WORK/mode/"bindings.json")
        if doc["models"]!={p:base[p] for p in PATHS}:raise ValueError("Shell changed")
        if mode=="Original":continue
        for name in HOUSES:
            key="greybox_01/"+name+("/second" if mode=="Other" else "")
            if doc["records"][name]!=identity(key):raise ValueError("Unexpected finish "+name)
        for p in PATHS:
            material="MI_Corner_Lime" if p==PATHS[-1] else "M_Court_Recess_Lime"
            if doc["slots"][p]!="/Game/Bench/Field/Reveal/"+material+"."+material:
                raise ValueError(("Different material",p))


def photo(shot):
    with Image.open(shot[0]) as img:return np.asarray(img.convert("RGB"),dtype=np.int16)


def contrast(a,b):
    return int((np.max(np.abs(a-b),axis=2)>22).sum())


def registration(patch,original):
    def error(a,b):return round(float(np.mean(np.abs(a-b))),3)
    return [error(patch,original),error(patch,np.roll(original,24,axis=1))]


def inspect(result):
    # Include the unchanged shop, two different streets, play heights and two lighting conditions.
    for k,minimum in (("whole_street",100000),("whole_entry",150000),("whole_detail",150000),
                      ("whole_corner",100000),("whole_streetSun",80000),("whole_westSun",10000),
                      ("whole_game40",7000),("whole_game90",1000),("whole_game150",350),
                      ("open_street",60000),("light_street",75000),("partial_street",25000),
                      ("ruin_corner",4500)):
        if result["different"][k]<minimum:raise ValueError(("Check visible treatment",k,result["different"][k]))
    if result["different"]["whole_shop"]>200:raise ValueError("Changed the shop")
    marks={mode+"_"+k for mode in ("Current","Other") for k in ("light","open","reset")}
    if set(result["mark"])!=marks:raise ValueError("Check all surviving patches")
    for label,(same,shifted) in result["mark"].items():
        if not (same<4. and shifted>same*2):raise ValueError(("Check lower wall",label,same,shifted))
    # Matched schedules include smoke. Reject incomplete or visibly divergent restarts.
    if set(result["restart"])!=set(POSES):raise ValueError("Incomplete repeat")
    for key in POSES:
        if result["restart"][key]>200:raise ValueError(("Check fresh launch",key,result["restart"][key]))


def review(valid,full=False,save=False):
    check_sources(full)
    if "renewal" not in read(WORK/"Other/bindings.json"):raise ValueError("Old damage masks")
    for mode in ("Current","Other"):
        logs={"Import":"Verified limewash for six static models"}
        if mode=="Other":logs["Undercoat"]="Verified alternate plaster and runoff"
        for stem,token in logs.items():
            log=(WORK/mode/(stem+".log")).read_text(encoding="utf-8-sig")
            if token not in log or re.search(BAD,log):raise ValueError(stem)
    groups={m:frames(m,valid) for m in MODES}
    before=WORK/"First"
    first=frames("Current",valid,before)
    for k,v in read(before/"original.json").items():
        if digest(before/"Current"/k)!=v:raise ValueError(k)
    if (STATIC/"Current/Current.log").stat().st_mtime_ns<=(before/"original.json").stat().st_mtime_ns:
        raise ValueError("Check repeat launch")
    all_sets={**groups,"First":first}
    data=dict(images={m:{k:digest(p[0]) for k,p in group.items()} for m,group in all_sets.items()},
              sources={m:digest(WORK/m/"bindings.json") for m in MODES},
              different={},restart={},mark={})
    for k in POSES:
        for each in ("Original","Other","First"):
            match(k.split("_")[1],groups["Current"][k][1],all_sets[each][k][1],targets={})
    if save:
        for k in POSES:
            current=photo(groups["Current"][k])
            data["different"][k]=contrast(current,photo(groups["Other"][k]))
            data["restart"][k]=contrast(current,photo(first[k]))
        for mode in ("Current","Other"):
            # A 98 x 45 sample below the red letterbox stays on the standing wall through state 2.
            def panel(stage):
                return photo(groups[mode][stage+"_street"])[661:706,852:950].copy()
            base=panel("whole")
            for k in ("light","open","reset"):
                data["mark"][mode+"_"+k]=registration(panel(k),base)
        print("Finish difference",data["different"],flush=True)
        print("Restart",data["restart"],"letterbox",data["mark"],flush=True)
        inspect(data)
        (WORK/"review.json").write_text(json.dumps(data,indent=1))
    else:
        stored=read(WORK/"review.json")
        for key in ("images","sources"):
            if data[key]!=stored[key]:raise ValueError("Review changed "+key)
        inspect(stored)
    return groups


if __name__=="__main__":
    import sys
    from gallery import valid
    if sys.argv[1:] not in ([],["--full"]):raise SystemExit("Optional --full rehashes all project files")
    review(valid,full="--full" in sys.argv,save=True)
