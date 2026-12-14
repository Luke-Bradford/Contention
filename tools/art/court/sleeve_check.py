"""Keep paired frames, material assignments, poses and rig checks together."""
import re
from pathlib import Path
import numpy as np
from PIL import Image
from sleeve_project import WORK,HERE,BUILD,BASE,TEAMS,MODES,MESH,read,digest,verify
from field_check import signature
from field_snapshot import CORE
from fabric_check import ISSUES,difference
from rose_battle import match
from apron_check import AERIAL

ROOT=WORK/"Shots"
RECIPE=HERE/"sleeve_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
STAGE={"Backs":"backs","ADC and EDP":"pair","ADC":"adc","EDP":"edp","Full stride":"walk",
        "40 m":"game40","90 m":"game90","Low sun":"groupSun","Backs in sun":"backSun","40 m in sun":"game40Sun"}
EARLY=read(HERE/"sleeve_field.json")
FIELD={"ADC close":"adcNear","EDP close":"edpNear","ADC 40 m":"adc40","EDP 40 m":"edp40","ADC 90 m":"adc90",
       "EDP 90 m":"edp90","ADC tint 40 m":"adc40Tint","EDP tint 40 m":"edp40Tint",
       "ADC tint 90 m":"adc90Tint","EDP tint 90 m":"edp90Tint"}


def check_source():
    data=read(BUILD/"report.json")
    for source in (data["inputs"],read(BUILD/"readback.json")):
        for path,sha in source.items():
            if digest(Path(path))!=sha:
                raise ValueError(path)
    for team in TEAMS:
        row=data[team]
        if not (len(row["rig"])==53 and row["error_cm"]<.05 and len(row["lods"])==3):
            raise ValueError(team)
        for i,lod in enumerate(row["lods"]):
            def worst(metric):
                return [max(item[metric] for item in lod[k].values()) for k in ("before","after")]
            old,new=worst("max_mm")
            a,b=worst("elbow_mm")
            if (new>=old or b>a+.01 or (not i and new>old*.36) or
                    any(sum(m["frames"] for m in lod[k].values())!=855 for k in ("before","after"))):
                raise ValueError(("Sleeve motion",team,i,old,new,a,b))


def run(mode,full):
    verify(mode,full=full)
    folder=ROOT/mode
    trial=WORK/mode/"Trial"
    for k,path in (("report",WORK/mode/"record.json"),("script",HERE/"sleeve.ps1"),
                   ("runtime",trial/CORE[3]),("views",RECIPE)):
        if signature(ROOT,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    if (re.search(ISSUES,logs+imp) or "Verified private Sleeve "+mode not in imp or
        "Battle view done:" not in logs or "LogExit: Exiting." not in logs or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs or
        "Battle tick 1200 hash 74c59d1b4c411375" not in logs or
        any(f"Battle view: faction {k} drawn with 4 soldier model variant(s)" not in logs for k in TEAMS) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.SoldierTint (\d+)",logs)!=["0","1"] or
        logs.count("taken with size: 1920 x 1080")!=len(POSES) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(POSES)):
        raise ValueError("Inspect infantry logs for "+mode)
    return read(WORK/mode/"record.json")


def camera(k,a,b):
    values=[float(v) for v in VIEWS[k].split()]
    key=re.sub(r"^(tint|field)(?=[0-9])","game",k)
    if key.endswith("E"):
        key=key[:-1]+("Sun" if k.startswith("tint") else "")
    match(key,a,b,{})
    if len(values)==3:
        h=int(re.search(r"\d+",key).group())
        dx,dy=AERIAL[h]
        x,y,yaw=values
        base={520:.100,206:.25844,300:.42781}[x]
        values=[x+dx,y+dy,h+base,a["pitch_deg"],yaw,50]
    np.testing.assert_allclose([*a["eye_sim_m"],a["eye_z_m"],a["pitch_deg"],a["yaw_deg"],a["fov_h_deg"]],
                               values,rtol=0,atol=.003)


def early_run(mode,work=WORK,report="record.json"):
    base=work/"Field"
    trial=work/mode/"Trial"
    for k,path in (("report",work/mode/report),("script",HERE/(work.name.lower()+"_field.ps1")),
                   ("runtime",trial/CORE[3]),("views",HERE/"sleeve_field.json")):
        if signature(base,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(base/mode/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(ISSUES,logs) or "Battle view done:" not in logs or
        "LogExit: Exiting." not in logs or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs or
        any(f"Battle view: faction {k} drawn with 4 soldier model variant(s)" not in logs for k in TEAMS) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.SoldierTint (\d+)",logs)!=
        ["0"]+[str(int(k.endswith("Tint"))) for k in EARLY] or
        logs.count("taken with size: 1920 x 1080")!=len(EARLY) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(EARLY)):
        raise ValueError("Check early frames "+mode)


def early_camera(k,a,b,plan=EARLY,sun=False):
    sky='Sun' if sun else ''
    values=[float(v) for v in plan[k].split()]
    if len(values)==3:
        h=int(re.search(r"\d+",k).group())
        match("game"+str(h)+sky,a,b,{})
        dx,dy=AERIAL[h]
        x,y,yaw=values
        if abs(a["eye_z_m"]-h)>3:
            raise ValueError(k)
        values=[x+dx,y+dy,a["eye_z_m"],a["pitch_deg"],yaw,50]
    else:
        match(k+sky,a,b,{})
    np.testing.assert_allclose([*a["eye_sim_m"],a["eye_z_m"],a["pitch_deg"],a["yaw_deg"],a["fov_h_deg"]],
                               values,rtol=0,atol=.003)


def tape_masks(im):
    def color(area,blue=False):
        r,g,b=area.transpose(2,0,1)
        return (b>r+36)&(b>g+14) if blue else (r>g+20)&(r>b+20)
    return [color(im[331:414,470:570],True),color(im[312:405,1230:1331]),color(im[580:692,1180:1380])]


def markings(im):
    return [int(m.sum()) for m in tape_masks(im)]


def pairs(base,views,valid):
    results={}
    for i,k in enumerate(views,1):
        paths=[base/m/f"{m}_{i:02}_{k}.png" for m in MODES]
        spec=[]
        pixels=[]
        for p,mode in zip(paths,MODES):
            valid(p,(1920,1080))
            meta=p.parent/(k+".json")
            if not p.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=(WORK/mode/"record.json").stat().st_mtime_ns:
                raise ValueError("Stale "+str(p))
            spec.append(read(meta))
            with Image.open(p) as image:
                pixels.append(np.asarray(image,dtype=np.int16)[:,:,:3])
        (camera if base==ROOT else early_camera)(k,*spec)
        left,right=pixels
        changed=np.abs(right-left).max(2)>22
        print(k,int(changed.sum()),int(changed[200:880,480:1440].sum()))
        if k in ("pair","groupSun","returnView"):
            print("ID marks",markings(left),markings(right))
            # Fabric in shadow has lower absolute contrast. Require the
            # patches at the same locations on both the original and new body.
            covered=[(a&b).sum()/max(1,a.sum()) for a,b in zip(tape_masks(left),tape_masks(right))]
            print("Mark overlap",list(map(float,covered)))
            if min(*markings(left),*markings(right))<400 or min(covered)<.58:
                raise ValueError("Check blue shoulder and red bands")
            if k=="pair":
                first=pixels
            elif k=="returnView" and max(difference(a,b)["mean"] for a,b in zip(first,pixels))>9:
                raise ValueError("Repeat camera")
        if k in STAGE.values():
            if k.startswith("game"):
                if changed[380:725,815:1105].sum()<45:
                    raise ValueError("Inspect figures "+k)
            elif changed.sum()<16000:
                raise ValueError("Inspect uniform "+k)
        if k in FIELD.values() and changed.sum()<80:
            raise ValueError("Inspect squad "+k)
        results[k]=paths[::-1]
    return results


def verify_actors(a,b):
    if len(a["actors"])!=2 or [r["team"] for r in a["actors"]]!=list(TEAMS):
        raise ValueError("Missing characters")
    for p,q in zip(a["actors"],b["actors"],strict=True):
        if dict(p,actor=q["actor"])!=q or p["phase"]!=.41:
            raise ValueError("Pose mismatch")
        team=p["team"]
        old,new=[row["models"][team] for row in (a,b)]
        tag="M_Cloth_"+team
        if (old["lods"]!=3 or old["mesh"].split(".")[0]!="/Game/"+MESH[team][8:-7] or
                new!=dict(old,slots=dict(old["slots"],Kit="/Game/Bench/Field/Sleeve/"+tag+"."+tag))):
            raise ValueError("Check clothing bindings "+team)


def cards(valid,image,full=True):
    check_source()
    verify_actors(*(run(mode,full) for mode in MODES))
    for mode in MODES:
        early_run(mode)
    stage=pairs(ROOT,VIEWS,valid)
    live=pairs(WORK/"Field",EARLY,valid)
    def make(name,source,note,mapping,files):
        return dict(name=name,source=source,note=note,primary="Revised",baseline="Earlier kit",
                    views={label:image(files[k][0]) for label,k in mapping.items()},
                    installed={label:image(files[k][1]) for label,k in mapping.items()})
    return [
        make("Squad uniforms","Unreal · private Battle map",
             "One role per side wears the revised kit. Look at the sleeve, high collar and pack. Squads move between captures. Tint turns on the team overlay in the same overcast light.",FIELD,live),
        make("Two uniforms","Unreal · posed in Battle",
             "Two clothing models at the same point in their walking cycle, without hand props. Compare the elbows, shoulder fit, ADC blue patch and EDP red bands. The colour overlay is off.",STAGE,stage)]
