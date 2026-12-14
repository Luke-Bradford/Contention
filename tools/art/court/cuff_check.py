"""Guard the posed and moving comparisons against stale rigs, open cuffs and cast changes."""
from pathlib import Path
import numpy as np
from PIL import Image
from cuff_project import HERE,WORK,PREVIOUS,SOURCE,BUILD,TEAMS,MODES,digest,read,verify
import march_check as staged
import seam_check as previous
import drape_check as prior

RECIPE=prior.RECIPE
VIEWS=prior.VIEWS
FITTING={"EDP close":"handE","ADC close":"handA","EDP group":"frontE","ADC group":"frontA",
         "EDP profile":"edpSide","ADC profile":"adcSide"}


def movement(stats,i):
    names={"Walk","Run","Idle","Prone","Kneel","Crawl"}
    for key in (("wrists","pockets") if i<2 else ("wrists",)):
        clips=stats[key]
        if set(clips)!=names or sum(v["frames"] for v in clips.values())!=855:
            raise ValueError("Incomplete replay")
        for v in clips.values():
            if key=="pockets":
                if v["contact"]:
                    raise ValueError("Check chest")
            elif (v["self_hit"] or v["arm_hit"] or not 0<=v["mm"]<(6.,6.,27.)[i]
                    or not 0<=v["glove_mm"]<(12.,14.,17.)[i]):
                raise ValueError("Check wrist fit")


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
        if data[t]["rig"]!=base[t]["rig"]:
            raise ValueError("Changed skeleton")
        for i,(a,b,stats) in enumerate(zip(base[t]["lods"],data[t]["lods"],tests[t],strict=True)):
            if a["triangles"]!=b["original"] or b["triangles"]>a["triangles"]*(1.03 if not i else 1.):
                raise ValueError("Mesh budget "+t)
            if t=="edp":
                r,s=b["brim"]["before"],b["brim"]["after"]
                if min(r["blocked"])<30 or max(s["blocked"])>17 or s["overlap"][-1]>r["overlap"][-1]:
                    raise ValueError("Helmet profile")
            if set(b["seams"])!={"l","r"}:
                raise ValueError("Both hands")
            for side,seam in b["seams"].items():
                if (not seam["closed"] or seam["old_open"]<9 or seam["rings"]!=(9,3,1)[i]
                        or seam["faces"]!=seam["glove"]+seam["shirt"]+seam["rings"]*(40,20,12)[i]):
                    raise ValueError("Cuff topology")
                if b["arms"][side]["peak_mm"]>14 or b["arms"][side]["tailored"]<5:
                    raise ValueError("Sleeve shape")
            movement(stats,i)
            print(t,i,"triangles",a["triangles"],b["triangles"],"cuff and glove maximum",
                  *(round(max(r[k] for r in stats["wrists"].values()),2) for k in ("mm","glove_mm")))


def check(mode,full):
    verify(mode,full=full)
    fit=staged.capture(mode,WORK,"fit.json",RECIPE)
    ref=read(SOURCE/mode/"fit.json")
    if any(fit[k]!=ref[k] for k in ("actors","models","mode")):
        raise ValueError("Cast changed")
    return prior.check(mode,False)


def fitting(valid,image,paths):
    current,baseline={},{}
    level="Individual"
    for label,key in FITTING.items():
        i=list(VIEWS).index(key)+1
        old=SOURCE/"Shots"/level/f"{level}_{i:02}_{key}.png"
        new=paths[key][0]
        valid(old,(1920,1080))
        m=old.parent/(key+".json")
        if not old.stat().st_mtime_ns>=m.stat().st_mtime_ns>=(SOURCE/level/"fit.json").stat().st_mtime_ns:
            raise ValueError("Stale control "+key)
        staged.camera(key,read(m),read(new.parent/(key+".json")),VIEWS)
        with Image.open(old) as a,Image.open(new) as b:
            delta=np.abs(np.asarray(a.convert("RGB"),np.int16)-np.asarray(b.convert("RGB"),np.int16)).max(2)
            print(label,"centre",int((delta[245:893,375:1480]>20).sum()))
            if (delta[245:893,375:1480]>20).sum()<1600:
                raise ValueError("Inspect silhouette "+key)
            if key.startswith("hand") and (delta[530:905,690:1180]>20).sum()<5000:
                raise ValueError("Check sleeve "+key)
            if key=="handE" and (delta[285:468,865:1110]>20).sum()<2300:
                raise ValueError("Check EDP rim")
        current[label]=image(new)
        baseline[label]=image(old)
    return dict(name="Sleeves and helmets",source="Unreal · posed in Battle",
                primary="Fitted",baseline="Earlier fit",
                note="Look under the EDP helmet rim, then follow the sleeve from shoulder to glove. The clothes, hand poses, camera and lighting stay fixed.",
                views=current,installed=baseline)


def cards(valid,image,full=True):
    geometry()
    staged.verify_actors(*(check(mode,full) for mode in MODES))
    paths=staged.pairs(valid,WORK,"fit.json",VIEWS)
    def make(title,note,items):
        return dict(name=title,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={name:image(paths[k][0]) for name,k in items.items()},
                    installed={name:image(paths[k][1]) for name,k in items.items()})
    return [
        make("Individual kit","Compare the same six empty-handed poses. Each person keeps their own print, fading and luggage across views. Try Low sun or 40 m. Squad uniforms shows moving characters.",previous.GROUP),
        fitting(valid,image,paths),
        prior.fitting(valid,image,paths),
        previous.fitting(valid,image,paths),
        make("Pack details","Compare the dry bag and bedroll on ADC with the folded canvas and twin pouches on EDP. Each group also has a plain pack.",previous.DETAIL),
        previous.live(valid,image,WORK)]
