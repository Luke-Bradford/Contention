"""Checks for the replacement bodies in the same staged cast and in running squads."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from seam_project import HERE,WORK,UNIFORMS,BUILD,PACK,SOURCE,TEAMS,MODES,digest,read,verify
import march_check as staged
import sleeve_check as field
from field_snapshot import CORE

RECIPE=HERE/"seam_views.json"
VIEWS=read(RECIPE)
GROUP={}
for label,k in staged.GROUP.items():
    if k=="front":
        GROUP.update({"ADC front":"frontA","EDP front":"frontE"})
    else:
        GROUP[label]=k
DETAIL=staged.DETAIL
FITTING={"ADC collar":"napeA","EDP collar":"napeE","ADC belt":"beltA","EDP belt":"beltE"}


def geometry():
    doc=read(BUILD/"report.json")
    for source in (doc["inputs"],read(BUILD/"readback.json")):
        for file,sha in source.items():
            if digest(Path(file))!=sha:
                raise ValueError("Geometry drift "+file)
    staged.check_assets(read(PACK/"outfits.json"))
    baseline=read(UNIFORMS/"Build/report.json")
    for t in TEAMS:
        if doc[t]["rig"]!=baseline[t]["rig"] or len(doc[t]["rig"])!=53:
            raise ValueError("Skeleton mismatch "+t)
        for index,(old,lod) in enumerate(zip(baseline[t]["lods"],doc[t]["lods"],strict=True)):
            if (lod["original"]!=old["triangles"] or lod["triangles"]>1.1*old["triangles"] or
                    (index==2 and lod["original"]!=lod["triangles"])):
                raise ValueError("Check "+lod["fbx"])
            for clips in lod["clearance"].values():
                if sum(r["frames"] for r in clips.values())!=855 or any(r["contact"] for r in clips.values()):
                    raise ValueError("Pack collision")
            if index==2:
                continue
            for phase in ("before","after"):
                rows=lod[phase].values()
                if (sum(r["frames"] for r in rows)!=855 or
                      sum(r["hits"] for r in rows)!=(855 if phase=="before" else 0)):
                    raise ValueError("Inspect nape "+lod["fbx"])


def check(mode,full):
    verify(mode,full=full)
    fit=staged.capture(mode,WORK,"fit.json",RECIPE)
    previous=read(SOURCE/mode/"cast.json")
    if fit["actors"]!=previous["actors"] or fit["models"]!=read(UNIFORMS/"Tailored/record.json")["models"]:
        raise ValueError("Cast drift")
    return previous


def live(valid,image,work=WORK):
    mode="Individual"
    field.early_run(mode,work,"fit.json")
    field.early_run("Control")
    if digest(work/mode/"Trial"/CORE[3])!=digest(UNIFORMS/"Control/Trial"/CORE[3]):
        raise ValueError("Build mismatch")
    current={}
    earlier={}
    for label,k in field.FIELD.items():
        i=list(field.EARLY).index(k)+1
        prev=UNIFORMS/"Field/Control"/f"Control_{i:02}_{k}.png"
        now=work/"Field"/mode/f"{mode}_{i:02}_{k}.png"
        for p,record in [(now,work/mode/"fit.json"),(prev,UNIFORMS/"Control/record.json")]:
            valid(p,(1920,1080))
            if not p.stat().st_mtime_ns>=p.parent.joinpath(k+".json").stat().st_mtime_ns>=record.stat().st_mtime_ns:
                raise ValueError("Stale "+str(p))
        field.early_camera(k,read(prev.parent/(k+".json")),read(now.parent/(k+".json")))
        with Image.open(prev) as a,Image.open(now) as b:
            if (np.abs(np.array(a.convert("RGB"),np.int16)-np.array(b.convert("RGB"),np.int16)).max(2)>22).sum()<80:
                raise ValueError("Inspect squad "+label)
        current[label]=image(now)
        earlier[label]=image(prev)
    return dict(name="Squad uniforms",source="Unreal · private Battle map",
                note="One role on each side wears the revised uniform. These squads move between captures. Tint turns on the team overlay. Individual extras appear in the posed groups only.",
                primary="Revised",baseline="Earlier kit",views=current,installed=earlier)


def comparison(valid,image,paths,work,source,report,recipe,script,keys,labels):
    mode="Individual"
    base=work/"Fit"
    old=source/mode
    fresh=work/mode
    for k,p in (("report",old/report),("views",recipe),("script",script),
                ("runtime",old/"Trial"/CORE[3])):
        if staged.signature(base,mode,k)!=digest(p):
            raise ValueError("Check reference "+k)
    if digest(old/"Trial"/CORE[3])!=digest(fresh/"Trial"/CORE[3]):
        raise ValueError("Different builds")
    shots=base/mode
    views=read(recipe)
    logs=(shots/"Individual.log").read_text(encoding="utf-8-sig")
    if (re.search(staged.ISSUES,logs) or "Battle view done:" not in logs or "LogExit: Exiting." not in logs
            or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs
            or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(keys)
            or logs.count("taken with size: 1920 x 1080")!=len(keys)):
        raise ValueError("Close capture")
    current={}
    earlier={}
    for label,k in labels.items():
        a=shots/f"Individual_{keys.index(k)+1:02}_{k}.png"
        b=paths[k][0]
        valid(a,(1920,1080))
        recipe=shots/(k+".json")
        if not a.stat().st_mtime_ns>=recipe.stat().st_mtime_ns>=(old/report).stat().st_mtime_ns:
            raise ValueError(k)
        staged.camera(k,read(recipe),read(b.parent/(k+".json")),views)
        with Image.open(a) as x,Image.open(b) as y:
            delta=np.abs(np.array(x.convert("RGB"),np.int16)-np.array(y.convert("RGB"),np.int16)).max(2)
            count=(delta[225:925,430:1520]>22).sum()
            print(label,int(count))
            if count<1200:
                raise ValueError("Inspect "+k)
        earlier[label]=image(a)
        current[label]=image(b)
    return current,earlier


def fitting(valid,image,paths):
    current,earlier=comparison(valid,image,paths,WORK,SOURCE,"cast.json",RECIPE,
                              HERE/"seam_reference.ps1",("beltA","beltE","napeA","napeE"),FITTING)
    return dict(name="Collars and belts",source="Unreal · posed in Battle",primary="Refitted",baseline="Earlier fit",
                note="Look for jacket fabric poking through the old collar and compare the pocket flaps. Each view holds the pose and luggage still.",
                views=current,installed=earlier)


def cards(valid,image,full=True):
    geometry()
    staged.verify_actors(*(check(mode,full) for mode in MODES))
    paths=staged.pairs(valid,WORK,"fit.json",VIEWS)
    def make(title,note,items):
        return dict(name=title,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={name:image(paths[k][0]) for name,k in items.items()},
                    installed={name:image(paths[k][1]) for name,k in items.items()})
    return [
        make("Individual kit","Six fixed poses with empty hands. Compare repeated kit with individual print placement, fading, damp and luggage. Both groups wear the new collars and belt pockets. Choose Squad uniforms for moving characters.",GROUP),
        fitting(valid,image,paths),
        make("Pack details","Compare the dry bag and bedroll on ADC with the folded canvas and twin pouches on EDP. Each group also has a plain pack.",DETAIL),
        live(valid,image)]
