"""Keep the leg and pack comparisons tied to their matching private Battle captures."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
import canvas_project as canvas
from stride_project import BUILD,WORK,HERE,SOURCE,PREVIOUS,MODES,TEAMS,digest,read,parent,verify
from carry_check import staged,details,field,CORE,SCENARIO,TICK,EARLY,CLIPS
import carry_check as prior
import cuff_check as cuff
import drape_check as drape

RECIPE=HERE/"stride_views.json"
VIEWS=read(RECIPE)
FEET=tuple(k for k in VIEWS if k not in prior.VIEWS)
FITTING={"EDP heel":"heelE","ADC heel":"heelA","ADC front":"laceA","EDP front":"laceE",
         "ADC side":"sideA","EDP side":"sideE","ADC group":"kneesA","EDP group":"kneesE"}


def movement(stats):
    if set(stats)!={"l","r"}:
        raise ValueError("Missing foot")
    for r in stats.values():
        if not 0<=r["rest_mm"]<=1 or not 25<r["upper_mm"]<65:
            raise ValueError("Check upper against tread")
        clips=r["clips"]
        if {k:v["frames"] for k,v in clips.items()}!=CLIPS:
            raise ValueError("Incomplete replay")
        for v in clips.values():
            if v["cross"] or not 0<=v["growth_mm"]<45.:
                raise ValueError("Inspect foot deformation")
    steps=np.min([r["clips"]["Walk"]["walk_cm"] for r in stats.values()],axis=0)
    if steps.shape!=(45,) or not -3.5<steps.min()<=steps.max()<1.:
        raise ValueError("Check foot placement")
    return steps


def attachments(data,i):
    if set(data)!={"l","r"}:
        raise ValueError("Missing leg")
    for s in data.values():
        if s["extras"]!=(35 if not i else 0):
            raise ValueError("Missing trim")
        if {k:v["frames"] for k,v in s["clips"].items()}!=CLIPS:
            raise ValueError("Incomplete cuff replay")
        if any(v["floating"] or v["open"] for v in s["clips"].values()):
            raise ValueError("Detached boot part")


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
    for t in TEAMS:
        if data[t]["rig"]!=base[t]["rig"] or len(data[t]["lods"])!=3:
            raise ValueError("Changed skeleton or detail levels")
        for i,(a,b,stats) in enumerate(zip(base[t]["lods"],data[t]["lods"],tests[t],strict=True)):
            if (a["triangles"]!=b["original"] or b["triangles"]>=a["triangles"]
                    or b["triangles"]!=b["original"]+2*sum(b["additions"].values())-b["lost"]
                    or b["removed_bands"]!=(4 if i<2 else 0) or not b["lower"]
                    or b["tones"]!=a["tones"] or b["fixed_vertices"]!=a["fixed_vertices"]):
                raise ValueError("Boot topology or budget "+t)
            attachments(contact[t][i],i)
            step=movement(stats)
            print(t,i,a["triangles"],b["triangles"],"low foot cm",float(step.min()),float(step.max()))


def capture(mode,work=WORK,live=False,feet=False):
    root=WORK/"Fit" if feet else work/("Field" if live else "Shots")
    folder=root/mode
    trial=work/mode/"Trial"
    report=work/mode/"fit.json"
    recipe=HERE/"carry_field.json" if live else (prior.RECIPE if work==canvas.WORK and not feet else RECIPE)
    views=read(recipe)
    script=HERE/(work.name.lower()+("_field.ps1" if live else ".ps1"))
    if feet:
        script=HERE/"stride_reference.ps1"
        views=FEET
    for k,path in (("report",report),("script",script),("runtime",trial/CORE[3]),("views",recipe)):
        if staged.signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in (("cloud",) if live or feet else ("cloud","sun"))]
    tints=["0"]+([str(int(k.endswith("Tint"))) for k in views] if live else [])
    if not live and not feet:
        imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
        if re.search(staged.ISSUES,imp) or "Verified private "+work.name+" "+mode not in imp:
            raise ValueError("Check import "+mode)
    if (re.search(staged.ISSUES,logs) or SCENARIO not in logs or (not live and not feet and TICK not in logs)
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


def frame(valid,key,mode="Individual",work=WORK,live=False,feet=False):
    root=WORK/"Fit" if feet else work/("Field" if live else "Shots")
    recipe=FEET if feet else EARLY if live else VIEWS if work==WORK else prior.VIEWS
    path=root/mode/f"{mode}_{list(recipe).index(key)+1:02}_{key}.png"
    meta=path.parent/(key+".json")
    valid(path,(1920,1080))
    if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=(work/mode/"fit.json").stat().st_mtime_ns:
        raise ValueError("Stale "+str(path))
    return path,read(meta)


def difference(a,b):
    with Image.open(a) as x,Image.open(b) as y:
        return np.abs(np.array(x.convert("RGB"),np.int16)-np.array(y.convert("RGB"),np.int16)).max(2)


def fit(valid,image,paths):
    capture("Individual",canvas.WORK,feet=True)
    current,earlier={},{}
    for name,k in FITTING.items():
        old,meta=frame(valid,k,work=canvas.WORK,feet=True)
        new=paths[k][0]
        staged.camera(k,meta,read(new.parent/(k+".json")),VIEWS)
        delta=difference(new,old)
        n=int((delta[200:980,340:1580]>22).sum())
        print(name,n)
        if n<12000:
            raise ValueError("Inspect lower leg "+name)
        current[name]=image(new)
        earlier[name]=image(old)
    return dict(name="Boots and knees",source="Unreal · posed in Battle",views=current,installed=earlier,
                note="Follow the lifted heel to the trouser cuff. The two dark bands now move with the cloth. The walk still dips into the ground in some poses.",
                primary="Refitted",baseline="Earlier fit")


def packs(valid,image):
    capture("Individual",canvas.WORK)
    prior.check("Reference",False)
    current,earlier={},{}
    labels={"Dry bag":"drybag",**prior.PROFILE}
    for label,k in labels.items():
        new,meta=frame(valid,k,work=canvas.WORK)
        old,ref=frame(valid,k,"Reference",SOURCE)
        staged.camera(k,meta,ref,VIEWS)
        if k=="drybag" and (difference(new,old)[380:820,755:1040]>25).sum()<30000:
            raise ValueError("Check dry bag")
        current[label]=image(new)
        earlier[label]=image(old)
    return dict(name="Pack shapes",source="Unreal · posed in Battle",views=current,installed=earlier,
                note="ADC has a sand canvas dry bag and a tall side pocket. EDP carries a wider blanket roll. All six keep their original assignments. Try 90 m with and without low sun.",
                primary="New packs",baseline="Earlier packs")


def live(valid,image):
    capture("Individual",live=True)
    prior.capture("Individual",True)
    current,earlier={},{}
    for k in EARLY:
        new,meta=frame(valid,k,live=True)
        old,ref=frame(valid,k,work=SOURCE,live=True)
        if len(EARLY[k].split())==3:
            field.early_camera(k,meta,ref)
        else:
            staged.camera(k,meta,ref,EARLY)
        delta=difference(new,old)
        count=int((delta>20).sum())
        print("Legs in play",k,count)
        if k in ("edpNear","adcNear") and (delta[400:1000,680:1460]>20).sum()<1500:
            raise ValueError("Inspect live figure "+k)
    for label,k in field.FIELD.items():
        current[label]=image(frame(valid,k,live=True)[0])
        earlier[label]=image(frame(valid,k,work=SOURCE,live=True)[0])
    return dict(name="Squad uniforms",source="Unreal · private Battle map",
                note="The moving groups have the new boots on one role per side. Tint shows the team overlay. Individual finishes and accessories are still limited to the posed groups.",
                primary="Refitted",baseline="Earlier fit",views=current,installed=earlier)


def cards(valid,image,full=True):
    geometry()
    canvas.verify("Individual",full=full)
    staged.verify_actors(*(check(mode,full) for mode in MODES))
    paths=staged.pairs(valid,WORK,"fit.json",VIEWS)
    def make(title,note,items):
        return dict(name=title,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={name:image(paths[k][0]) for name,k in items.items()},
                    installed={name:image(paths[k][1]) for name,k in items.items()})
    close=staged.pairs(valid,prior.SOURCE,"fit.json",prior.VIEWS)
    return [
        make("Individual kit","Compare six fixed poses with and without personal clothing, wear and luggage. Switch to 40 m or Low sun to see which differences still show.",details.GROUP),
        fit(valid,image,paths),
        packs(valid,image),
        cuff.fitting(valid,image,close),
        drape.fitting(valid,image,close),
        details.fitting(valid,image,close),
        make("Pack details","ADC adds a canvas dry bag or a roll on top. EDP adds folded canvas or two pouches. Each group includes a person with just the basic pack.",details.DETAIL),
        live(valid,image)]
