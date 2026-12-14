"""Inspect the private glove and helmet comparison alongside current kit and running squads."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from glove_project import HERE,WORK,PREVIOUS,SOURCE,BUILD,TEAMS,MODES,digest,read,verify
import march_check as staged
import seam_check as previous
from field_snapshot import CORE

RECIPE=HERE/"glove_views.json"
VIEWS=read(RECIPE)
FITTING={"ADC close":"handA","EDP close":"handE","ADC group":"frontA","EDP group":"frontE"}


def geometry():
    previous.geometry()
    doc=read(BUILD/"report.json")
    strain=read(BUILD/"strain.json")
    for source in (doc["inputs"],read(BUILD/"readback.json"),strain["inputs"]):
        for file,sha in source.items():
            if digest(Path(file))!=sha:
                raise ValueError("Geometry drift "+file)
    baseline=read(PREVIOUS/"report.json")
    for t in TEAMS:
        if doc[t]["rig"]!=baseline[t]["rig"]:
            raise ValueError("Rig changed")
        for i,(old,lod) in enumerate(zip(baseline[t]["lods"],doc[t]["lods"],strict=True)):
            after=strain[t]["after"][i]
            prior=strain[t]["before"][i]["clips"]
            if after["hands"]!=lod["hands"] or sum(v["frames"] for v in after["clips"].values())!=855:
                raise ValueError("Check hand assignment")
            for clip,result in after["clips"].items():
                if any(result[m]>prior[clip][m]+.001 for m in ("p99","worst")):
                    raise ValueError("New peak stretch in "+t+" "+clip)
            if i<2:
                if set(lod["wrist"])!={"l","r"} or any(not r["fixed"] or r["frames"]!=855 or r["travel_mm"]>9.
                                                       for r in lod["wrist"].values()):
                    raise ValueError("Wrist seam "+t)
                if after["clips"]["Run"]["worst"]>=13.:
                    raise ValueError("Check thumb during run "+t)
            print(t,i,lod["triangles"],lod["hands"],lod.get("borders"))
            if (lod["original"]!=old["triangles"] or lod["triangles"]>(1.05 if i==0 else 1.03)*old["triangles"]
                    or (i==2 and (lod["original"]!=lod["triangles"] or lod["band"]))
                    or (i<2 and (lod["band"]<120 or min(lod["borders"])<24 or len(lod["borders"])!=2))
                    or lod["hands"]<(810,180,58)[i]
                    or (t=="adc" and (lod["attached"]["max"]>=5 or not lod["attached"]["hits"]))):
                raise ValueError("Check "+lod["fbx"])


def check(mode,full):
    verify(mode,full=full)
    fit=staged.capture(mode,WORK,"fit.json",RECIPE)
    ref=read(SOURCE/mode/"fit.json")
    if any(fit[k]!=ref[k] for k in ("actors","models","mode")):
        raise ValueError("Cast drift")
    return previous.check(mode,False)


def fitting(valid,image,paths):
    current,earlier=previous.comparison(valid,image,paths,WORK,SOURCE,"fit.json",RECIPE,
                              HERE/"glove_reference.ps1",tuple(FITTING.values()),FITTING)
    # Fixed strips across each open palm. Confirm the glove is readable in
    # the final lit image even if the rest of the model looks different.
    for key,x,y in (("handA",801,790),("handE",795,630)):
        i=list(FITTING.values()).index(key)
        old=WORK/"Fit/Individual"/f"Individual_{i+1:02}_{key}.png"
        values=[]
        for path in (old,paths[key][0]):
            with Image.open(path) as im:
                samples=np.asarray(im.convert("L"))[y-14:y+14,x-42:x+42]
                values.append(np.percentile(samples,[10,50,90]))
        a,b=values
        print(key,"palm",a,b)
        if b[1]-a[1]<20. or b[2]-b[0]<15.:
            raise ValueError("Check glove shading "+key)
    return dict(name="Gloves and helmets",source="Unreal · posed in Battle",primary="Fitted",baseline="Loose bands",
                note="Follow the band around each helmet and check the open hands. Look for seams, leather palms and worn fingertips in the same light.",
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
        make("Individual kit","Compare the same six empty-handed poses. Each person keeps their own print, fading and luggage across views. Try Low sun or 40 m. Squad uniforms shows moving characters.",previous.GROUP),
        fitting(valid,image,paths),
        previous.fitting(valid,image,paths),
        make("Pack details","Compare the dry bag and bedroll on ADC with the folded canvas and twin pouches on EDP. Each group also has a plain pack.",previous.DETAIL),
        previous.live(valid,image,WORK)]
