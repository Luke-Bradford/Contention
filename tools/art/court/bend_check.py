"""Pose-matched Battle checks for knee contact, ankle fit and personal kit."""
from pathlib import Path
import re
import numpy as np
from bend_project import UNIFORMS,BUILD,WORK,HERE,SOURCE,PREVIOUS,MODES,POSES,TEAMS,digest,read,parent,verify
from stride_check import (staged,details,field,CORE,SCENARIO,EARLY,CLIPS,canvas,drape,cuff,
                          RECIPE,VIEWS,FITTING,movement,attachments,difference,packs)
import stride_check as prior
import carry_check as carry

KNEES=read(HERE/"bend_pose.json")
VANTAGE={"ADC kneeling":"capA","EDP kneeling":"capE","ADC shin":"shinA","EDP shin":"shinE",
         "ADC sole":"toeA","EDP sole":"toeE","ADC low":"baseA","EDP low":"baseE",
         "ADC trio":"groupA","EDP trio":"groupE"}
# Check all 18 angles. Keep just four per faction on the review page.
SELECTED=("ADC front","EDP front","ADC shin","EDP shin","ADC heel","EDP heel","ADC trio","EDP trio")


def panels(stats,feet,level):
    if set(stats)!={"l","r"}:
        raise ValueError("Check both knees")
    for side,clips in stats.items():
        if {k:v["frames"] for k,v in clips.items()}!=CLIPS:
            raise ValueError("Incomplete knee samples")
        if any(v["open"] or v["through"] for v in clips.values()):
            raise ValueError("Inspect knee attachment or face")
        knee=clips["Kneel"]
        if not -5.<knee["low_cm"]<=knee["sample_cm"]<=knee["high_cm"]<62.:
            raise ValueError("Inspect height")
        for step in feet[side]["clips"].values():
            if not 0.<=step["growth_mm"]<(12.,18.,26.)[level]:
                raise ValueError("Inspect ankle")


def geometry():
    prior.geometry()
    data=read(BUILD/"report.json")
    tests=read(BUILD/"motion.json")
    contact=read(BUILD/"contact.json")
    for files in (data["inputs"],read(BUILD/"readback.json"),tests["inputs"],contact["inputs"]):
        for file,sha in files.items():
            if digest(Path(file))!=sha:
                raise ValueError("Geometry drift "+file)
    base=read(PREVIOUS/"report.json")
    before=read(PREVIOUS/"motion.json")
    for t in TEAMS:
        if data[t]["rig"]!=base[t]["rig"] or len(data[t]["lods"])!=3:
            raise ValueError("Changed skeleton or detail levels")
        for i,(a,b,stats) in enumerate(zip(base[t]["lods"],data[t]["lods"],tests[t],strict=True)):
            if (a["triangles"]!=b["original"] or b["triangles"]>a["triangles"]+(0,64,24)[i]
                    or b["triangles"]!=b["original"]+2*sum(b["panel"].values())-b["lost"]
                    or sum(b["panel"].values())!=(288,72,36)[i] or b["additions"]!=a["additions"]
                    or b["tones"]!=a["tones"] or b["fixed_vertices"]!=a["fixed_vertices"]):
                raise ValueError("Check pad geometry "+t)
            attachments(contact[t][i],i)
            panels(contact["pads"][t][i],stats,i)
            np.testing.assert_allclose(movement(stats),movement(before[t][i]),rtol=0,atol=.002)
            print(t,i,b["triangles"],"right pad height cm",contact["pads"][t][i]["r"]["Kneel"]["sample_cm"])


def capture(mode,work=WORK,live=False):
    if work!=WORK or mode not in POSES:
        return prior.capture(mode,work,live)
    root=WORK/"Shots"
    folder=root/mode
    trial=work/mode/"Trial"
    report=work/mode/"fit.json"
    recipe=HERE/"bend_pose.json"
    views=KNEES
    script=HERE/"bend_pose.ps1"
    for k,path in (("report",report),("script",script),("runtime",trial/CORE[3]),("views",recipe)):
        if staged.signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud",)]
    tints=["0"]
    imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
    if re.search(staged.ISSUES,imp) or "Verified private Bend "+mode not in imp:
        raise ValueError("Check import "+mode)
    if (re.search(staged.ISSUES,logs) or SCENARIO not in logs
            or "Battle view done:" not in logs or "LogExit: Exiting." not in logs
            or any(f"Battle view: faction {k} drawn with 4 soldier model variant(s)" not in logs for k in TEAMS)
            or re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights
            or re.findall(r"-ContentionAt [\d.]+ s: Contention.SoldierTint (\d+)",logs)!=tints
            or logs.count("taken with size: 1920 x 1080")!=len(views)
            or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(views)):
        raise ValueError("Inspect "+str(folder))
    return read(report)


def check(mode,full):
    verify(mode,full=full)
    report=capture(mode)
    if any(report[k]!=read(SOURCE/mode/"fit.json")[k] for k in ("models","actors","mode")):
        raise ValueError("Cast drift")
    if digest(WORK/mode/"Trial"/CORE[3])!=digest(SOURCE/mode/"Trial"/CORE[3]):
        raise ValueError("Runtime mismatch")
    return prior.check(mode,False)


def frame(valid,key,mode="Individual",work=WORK,live=False):
    root=work/("Field" if live else "Shots")
    recipe=KNEES if mode in POSES else EARLY if live else VIEWS if work in (WORK,SOURCE) else carry.VIEWS
    path=root/mode/f"{mode}_{list(recipe).index(key)+1:02}_{key}.png"
    meta=path.parent/(key+".json")
    valid(path,(1920,1080))
    if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=(work/mode/"fit.json").stat().st_mtime_ns:
        raise ValueError("Stale "+str(path))
    return path,read(meta)


def pose_check(mode,full):
    verify(mode,full=full)
    report=capture(mode)
    source=parent(mode)
    old=read(source/"fit.json")
    if report["models"]!=old["models"] or len(report["actors"])!=6:
        raise ValueError("Check group")
    for j,(a,b) in enumerate(zip(report["actors"],old["actors"],strict=True)):
        b["clip"]=b["clip"].replace("A_Walk","A_Kneel")
        b["time"]=(199,45,145)[j%3]/30.
        duration=read(UNIFORMS/(a["person"]["team"]+"_poses.json"))["clips"]["Kneel"]["duration"]
        b["ref"]["phase"]=b["time"]/duration
        if a!=b or "A_Kneel" not in a["clip"]:raise ValueError("Pose drift")
    if digest(WORK/mode/"Trial"/CORE[3])!=digest(source/"Trial"/CORE[3]):
        raise ValueError("Runtime mismatch")
    return report["actors"]


def fit(valid,image,paths):
    current,earlier={},{}
    for name,k in {**VANTAGE,**FITTING}.items():
        if k in KNEES:
            old,meta=frame(valid,k,"Reference")
            new,actual=frame(valid,k,"Kneel")
            staged.camera(k,meta,actual,KNEES)
        else:
            old,meta=prior.frame(valid,k)
            new=paths[k][0]
            staged.camera(k,meta,read(new.parent/(k+".json")),VIEWS)
        delta=difference(new,old)
        n=int((delta[125:1020,190:1700]>22).sum())
        print(name,n)
        if n<500:raise ValueError("Inspect leg "+name)
        if name in SELECTED:
            current[name]=image(new)
            earlier[name]=image(old)
    return dict(name="Boots and knees",source="Unreal · posed in Battle",
                views={k:current[k] for k in SELECTED},installed={k:earlier[k] for k in SELECTED},
                note="Look at the curved pads, then choose ADC shin and EDP shin to compare the ankle fold. The EDP knee still floats above the track.",
                primary="Curved pads",baseline="Earlier fit")


def live(valid,image):
    capture("Individual",live=True)
    carry.capture("Individual",True)
    current,earlier={},{}
    for k in EARLY:
        new,meta=frame(valid,k,live=True)
        old,ref=prior.frame(valid,k,work=carry.WORK,live=True)
        if len(EARLY[k].split())==3:
            field.early_camera(k,meta,ref)
        else:
            staged.camera(k,meta,ref,EARLY)
        delta=difference(new,old)
        count=int((delta>20).sum())
        print("Legs in play",k,count)
        # ADC shows one boot in full, with the near knee at the bottom edge.
        if k=="adcNear" and (delta[850:1020,1130:1260]>20).sum()<1500:
            raise ValueError("Inspect the ADC boot")
        if k in ("edpNear","adcNear") and (delta[400:1000,680:1460]>20).sum()<1500:
            raise ValueError("Inspect live figure "+k)
    for label,k in field.FIELD.items():
        current[label]=image(frame(valid,k,live=True)[0])
        earlier[label]=image(prior.frame(valid,k,work=carry.WORK,live=True)[0])
    return dict(name="Squad uniforms",source="Unreal · private Battle map",
                note="Compare the moving groups before and after the boot and knee work. One role per side has the new legs. Tint shows the team overlay. Personal kit is still limited to the posed groups.",
                primary="Refitted",baseline="Earlier fit",views=current,installed=earlier)


def cards(valid,image,full=True):
    geometry()
    canvas.verify("Individual",full=full)
    staged.verify_actors(*(check(mode,full) for mode in MODES))
    if pose_check("Reference",full)!=pose_check("Kneel",full):
        raise ValueError("Unmatched kneeling groups")
    paths=staged.pairs(valid,WORK,"fit.json",VIEWS)
    def make(title,note,items):
        return dict(name=title,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={name:image(paths[k][0]) for name,k in items.items()},
                    installed={name:image(paths[k][1]) for name,k in items.items()})
    close=staged.pairs(valid,carry.SOURCE,"fit.json",carry.VIEWS)
    return [
        make("Individual kit","Each side shares one model. Compare the pattern, wear and bags assigned to each person. The same six people keep their kit at 40 m, 90 m and in low sun.",details.GROUP),
        fit(valid,image,paths),
        packs(valid,image),
        cuff.fitting(valid,image,close),
        drape.fitting(valid,image,close),
        details.fitting(valid,image,close),
        make("Pack details","ADC adds a canvas dry bag or a roll on top. EDP adds folded canvas or two pouches. Each group includes a person with just the basic pack.",details.DETAIL),
        live(valid,image)]
