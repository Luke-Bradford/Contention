"""Verify matched Battle renders of pack shapes, wear and individual accessories."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from carry_project import HERE,WORK,SOURCE,PREVIOUS,BUILD,MODES,RUNS,TEAMS,read,digest,verify
from field_snapshot import CORE
import march_check as staged
import sleeve_check as field
import seam_check as details
import cuff_check as prior

VIEWS=prior.VIEWS
RECIPE=prior.RECIPE
EARLY=read(HERE/"carry_field.json")
PROFILE={k:details.GROUP[k] for k in ("All six","ADC","EDP","40 m","90 m","Low sun","40 m in sun","90 m in sun")}
CLIPS=dict(Walk=45,Run=45,Idle=240,Prone=239,Kneel=239,Crawl=47)
SCENARIO="Battle started on greybox_01, scenario slice (seed 1, data hash 27ef677eb96c789c)"
TICK="Battle tick 1200 hash 900bc531b2ca886f"


def movement(team,stats):
    addons={"adc":{"bedroll","drybag"},"edp":{"wrap","pannier"}}
    if set(stats)!=addons[team]|{"base"}:
        raise ValueError("Missing load")
    for series in stats.values():
        if {k:v["frames"] for k,v in series.items()}!=CLIPS or any(v["contact"] or v["joints"] for v in series.values()):
            raise ValueError("Check movement "+team)


def geometry():
    prior.geometry()
    data=read(BUILD/"report.json")
    tests=read(BUILD/"motion.json")
    for files in (data["inputs"],read(BUILD/"readback.json"),tests["inputs"]):
        for file,sha in files.items():
            if digest(Path(file))!=sha:
                raise ValueError("Geometry drift "+file)
    base=read(PREVIOUS/"report.json")
    for t in TEAMS:
        if data[t]["rig"]!=base[t]["rig"] or len(data[t]["lods"])!=3:
            raise ValueError("Changed skeleton or detail levels")
        for i,(a,b,stats) in enumerate(zip(base[t]["lods"],data[t]["lods"],tests[t],strict=True)):
            if (a["triangles"]!=b["original"] or b["triangles"]>a["triangles"]+(1250,320,55)[i]
                    or b["triangles"]!=b["original"]+sum(b["additions"].values())-b["lost"]
                    or bool(b["lost"])!=(t=="edp") or not b["fixed_vertices"]
                    or not {"panel","roll" if t=="edp" else "gusset"}<=set(b["tones"])):
                raise ValueError("Check pack topology "+t)
            movement(t,stats)
            print("Pack",t,i,a["triangles"],b["triangles"])


def capture(mode,live=False):
    root=WORK/("Field" if live else "Shots")
    folder=root/mode
    trial=WORK/mode/"Trial"
    report=WORK/mode/"fit.json"
    recipe=HERE/"carry_field.json" if live else RECIPE
    views=read(recipe)
    script=HERE/("carry_field.ps1" if live else "carry.ps1")
    for k,path in (("report",report),("script",script),("runtime",trial/CORE[3]),("views",recipe)):
        if staged.signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in (("cloud",) if live else ("cloud","sun"))]
    tints=["0"]+([str(int(k.endswith("Tint"))) for k in views] if live else [])
    if not live and mode!="Reference":
        imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
        if re.search(staged.ISSUES,imp) or "Verified private Carry "+mode not in imp:
            raise ValueError("Check import "+mode)
    if (re.search(staged.ISSUES,logs) or SCENARIO not in logs or (not live and TICK not in logs)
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
    fit=capture(mode)
    original="Individual" if mode=="Reference" else mode
    ref=read(SOURCE/original/"fit.json")
    if any(fit[k]!=ref[k] for k in ("actors","models")) or fit["mode"]!=mode:
        raise ValueError("Cast changed")
    if mode=="Reference":
        if fit["files"]!=ref["files"]:
            raise ValueError("Missing reference")
        return
    return prior.check(mode,False)


def frame(mode,key,valid,live=False):
    root=WORK/("Field" if live else "Shots")/mode
    views=EARLY if live else VIEWS
    i=list(views).index(key)+1
    path=root/f"{mode}_{i:02}_{key}.png"
    meta=root/(key+".json")
    valid(path,(1920,1080))
    if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=(WORK/mode/"fit.json").stat().st_mtime_ns:
        raise ValueError("Stale "+str(path))
    return path,read(meta)


def compare(valid,image,live=False):
    if live:
        for mode in ("Individual","Reference"):
            capture(mode,True)
    current,earlier={},{}
    for key in (EARLY if live else VIEWS):
        a,old=frame("Reference",key,valid,live)
        b,now=frame("Individual",key,valid,live)
        if live:
            if len(EARLY[key].split())==3:
                if EARLY[key]!=field.EARLY[key]:
                    raise ValueError("Check game height "+key)
                field.early_camera(key,old,now)
            else:
                staged.camera(key,old,now,EARLY)
        else:
            staged.camera(key,old,now,VIEWS)
        with Image.open(a) as x,Image.open(b) as y:
            delta=np.abs(np.array(x.convert("RGB"),np.int16)-np.array(y.convert("RGB"),np.int16)).max(2)
        if live:
            # Test the figures' area. Distant actors occupy a fraction of the
            # screen, while an empty close camera can show wind across fields.
            n=int((delta[300:800,400:1600]>22).sum())
            print("Moving",key,n)
            minimum=2000 if len(EARLY[key].split())==6 else round(80*(40/int(key[3:5]))**2)
            if n<minimum:
                raise ValueError("Check moving squad "+key)
        elif key in ("both","groupSun","returnView"):
            hits=[int((delta[395:546,x-47:x+47]>20).sum()) for x in (225,463,780,1145,1360,1680)]
            print("Six packs",key,hits)
            if min(hits)<250:
                raise ValueError("Inspect packs "+key)
        elif key in ("adc","edp") and (delta[223:529,170:1710]>20).sum()<15000:
            raise ValueError("Check pack colours "+key)
        current[key]=b
        earlier[key]=a
    labels=field.FIELD if live else PROFILE
    views={name:image(current[k]) for name,k in labels.items()}
    installed={name:image(earlier[k]) for name,k in labels.items()}
    if live:
        return dict(name="Squad uniforms",source="Unreal · private Battle map",
                    note="One role per side carries the new pack. Squads move between views. Tint shows the team overlay. Personal bags and wear are still limited to the posed groups.",
                    primary="New packs",baseline="Earlier packs",views=views,installed=installed)
    return dict(name="Pack shapes",source="Unreal · posed in Battle",
                note="Look for the tall side pocket on the tan ADC packs and the low blanket roll on the green EDP packs. Each person keeps the same accessories in both views.",
                primary="New packs",baseline="Earlier packs",views=views,installed=installed)


def cards(valid,image,full=True):
    geometry()
    staged.verify_actors(*(check(mode,full) for mode in MODES))
    check("Reference",full)
    paths=staged.pairs(valid,WORK,"fit.json",VIEWS)
    def make(title,note,items):
        return dict(name=title,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={name:image(paths[k][0]) for name,k in items.items()},
                    installed={name:image(paths[k][1]) for name,k in items.items()})
    # The previous close comparisons keep each change isolated on one engine build.
    close=staged.pairs(valid,SOURCE,"fit.json",VIEWS)
    return [
        make("Individual kit","Compare six fixed poses with and without individual fabric, wear and bags. Switch to 40 m or Low sun to see which differences still show.",details.GROUP),
        compare(valid,image),
        prior.fitting(valid,image,close),
        prior.prior.fitting(valid,image,close),
        details.fitting(valid,image,close),
        make("Pack details","ADC adds a dark dry bag or a roll on top. EDP adds folded canvas or two pouches. Each group includes a person with just the basic pack.",details.DETAIL),
        compare(valid,image,True)]
