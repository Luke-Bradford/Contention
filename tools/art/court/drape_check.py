"""Check fitted pockets on two moving bodies and the fixed six-person review."""
from pathlib import Path
from drape_project import HERE,WORK,PREVIOUS,SOURCE,BUILD,TEAMS,MODES,digest,read,verify
import march_check as staged
import seam_check as previous
import glove_check as glove

RECIPE=HERE/"drape_views.json"
VIEWS=read(RECIPE)
FITTING={"ADC close":"chestA","EDP close":"chestE","ADC angle":"turnA","EDP angle":"turnE"}


def geometry():
    glove.geometry()
    data=read(BUILD/"report.json")
    contacts=read(BUILD/"contact.json")
    for source in (data["inputs"],read(BUILD/"readback.json"),contacts["inputs"]):
        for file,sha in source.items():
            if digest(Path(file))!=sha:
                raise ValueError("Geometry drift "+file)
    baseline=read(PREVIOUS/"report.json")
    for t in TEAMS:
        if data[t]["rig"]!=baseline[t]["rig"]:
            raise ValueError("Rig changed")
        for i,(orig,row) in enumerate(zip(baseline[t]["lods"],data[t]["lods"],strict=True)):
            if orig["triangles"]!=row["original"] or row["triangles"]>orig["triangles"]*1.03:
                raise ValueError("Size "+row["fbx"])
            if i==2:
                if row["triangles"]!=orig["triangles"] or row["vertices"]!=orig["vertices"]:
                    raise ValueError("Far mesh")
                continue
            if row["underlay"]["tucked"]["visible"] or row["underlay"]["original"]["visible"]<100:
                raise ValueError("Check vest backing "+t)
            if (sum(v["frames"] for v in row["tucked"].values())!=855 or
                    any(v["hits"] for v in row["tucked"].values())):
                raise ValueError("Check the waist at "+row["fbx"])
            old,new=[contacts[t][i][k] for k in ("original","folded")]
            if (set(old)!=set(new) or sum(v["frames"] for v in new.values())!=855 or
                    any(old[k]["frames"]!=v["frames"] or v["contact"] for k,v in new.items())):
                raise ValueError("Check moving pocket clearance "+row["fbx"])
            print(t,i,"vest",row["triangles"],"earlier contact",sum(v["contact"] for v in old.values()))
            if row["original"]-row["removed"]+sum(row["labels"].values())!=row["triangles"]:
                raise ValueError("Face count")
            if i==0 and (row["stitches"]!=36 or row["floating"]!=24):
                raise ValueError("Check removed stitches")
            if row["parts"]!=(9 if i else (15 if t=="adc" else 16)):
                raise ValueError("Check pocket attachments")


def check(mode,full):
    verify(mode,full=full)
    fit=staged.capture(mode,WORK,"fit.json",RECIPE)
    ref=read(SOURCE/mode/"fit.json")
    if any(fit[k]!=ref[k] for k in ("actors","models","mode")):
        raise ValueError("Cast drift")
    return glove.check(mode,False)


def fitting(valid,image,paths):
    current,earlier=previous.comparison(valid,image,paths,WORK,SOURCE,"fit.json",RECIPE,
                                HERE/"drape_reference.ps1",tuple(FITTING.values()),FITTING)
    return dict(name="Chest pockets",source="Unreal · posed in Battle",primary="Folded canvas",baseline="Rigid pockets",
                note="Check the flap edges, stitches and shadows between the three pockets. The poses, packs and light stay the same.",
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
        glove.fitting(valid,image,paths),
        previous.fitting(valid,image,paths),
        make("Pack details","Compare the dry bag and bedroll on ADC with the folded canvas and twin pouches on EDP. Each group also has a plain pack.",previous.DETAIL),
        previous.live(valid,image,WORK)]
