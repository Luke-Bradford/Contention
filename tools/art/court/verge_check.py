"""Require matching Battle views, stock quantities, real foliage slots and a visible effect."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_snapshot import ROOT,CORE,FIELD,digest
from field_check import read,signature
from home_check import POSES as HOMES,check_camera,drawn
from verge_project import check_project,MODELS,COPY,FOLDER,BUILD,DEST,WORK

DETAIL=("seat","hedge","margin","strip")
POSES=DETAIL+HOMES
ERROR=r": Error:|LogMaterial: Warning|Failed to compile Material|does not fit its polygon|degenerate tangent|nearly zero bi-normals"


def shot(root,pose,control=False):
    stage="VergeControl" if control else "Verge"
    return root/"Verge"/("Control" if control else "")/f"{stage}_{POSES.index(pose)+1:02}_{pose}.png"


def quantities(text):
    counts=[]
    for desc,term in (("dressing","objects"),("ground cover","clumps")):
        row,=re.findall("Map view: "+desc+r" (\d+) "+term+r": ([^\r\n]+)",text)
        cats=dict((k,int(n)) for k,n in re.findall(r"(\w+) (\d+)",row[1]))
        if sum(cats.values())!=int(row[0]):
            raise ValueError("Incomplete scatter counts")
        counts.append(cats)
    if (counts[0].get("hedge_mass"),counts[1].get("grass_rough"),counts[1].get("grass_verge"))!=(1123,682739,8489):
        raise ValueError("Review changed cover density")
    return counts


def bindings():
    records=read(WORK/"bindings.json")
    base=read(WORK/"stock.json")
    sources=read(WORK/"sources.json")
    expected={str(COPY/FOLDER/(k+".uasset")) for k in MODELS}
    expected.update(str(COPY/DEST/("M_"+k+".uasset")) for k in ("Blade","Cane","Hawthorn","Beech","Holly"))
    if not expected<=sources.keys() or signature(WORK,"","capture")!=digest(WORK/"sources.json"):
        raise ValueError("Missing or changed import")
    for src,sha in sources.items():
        if digest(Path(src))!=sha:
            raise ValueError("Changed source "+src)
    msg=(WORK/"Import.log").read_text(errors="replace")
    if "Imported winter plants" not in msg or re.search(ERROR,msg):
        raise ValueError("Inspect plant import")
    for name in MODELS:
        spec=read(BUILD/(name+".json"))
        data=records[name]
        leaf=["Hawthorn"]*4+["Beech"]*2+["Holly"]
        mats=["Cane",leaf[int(name[-1])]] if "hedge" in name else ["Blade"]
        expected=["/Game/Bench/Field/Verge/M_"+k+".M_"+k for k in mats]
        if (data["asset"]!=base[name]["asset"] or data["slots"]!=spec["slots"] or data["materials"]!=expected
                or data["nanite"] or data["triangles"]!=spec["triangles"]):
            raise ValueError("Wrong geometry or materials "+name)
        if len(mats)==1 and data["triangles"]>base[name]["triangles"]:
            raise ValueError("Cover exceeds stock triangle count "+name)
        low,high=np.array(spec["bounds"])*100
        np.testing.assert_allclose([data["min_cm"],data["max_cm"]],
            [[low[0],-high[1],low[2]],[high[0],-low[1],high[2]]],atol=.1,rtol=0)


def check(root=FIELD,valid=None):
    check_project()
    bindings()
    work=root/"Verge"
    hashes=read(work/"runtime.json")["signatures"]
    buildings={f["id"] for f in read(ROOT/CORE[4])["features"] if f["type"]=="building"}
    batches=[]
    for stage,folder in (("VergeControl",work/"Control"),("Verge",work)):
        msg=(folder/(stage+".log")).read_text(errors="replace")
        must=("Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)",
              "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)",
              "LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45",
              "LightRig lowsun pitch=-27 yaw=59 sky=4 angle=1.8 ev=12.45",
              "LightRig lowsun pitch=-27 yaw=132 sky=4 angle=1.8 ev=12.45","Battle view done:")
        if any(item not in msg for item in must) or re.search(ERROR,msg):
            raise ValueError("Incorrect game setup "+stage)
        if drawn(msg,False,buildings)!=13:
            raise ValueError("Missing houses")
        batches.append(quantities(msg))
        for n,k in (("runtime",CORE[3]),("game","Config/DefaultGame.ini")):
            if signature(folder,"",n)!=hashes[k]:
                raise ValueError("Build changed "+stage)
    if batches[0]!=batches[1]:
        raise ValueError("Different placement counts")
    changed={}
    for pose in POSES:
        a=read(work/(pose+".json"))
        b=read(work/"Control"/(pose+".json"))
        check_camera(a,b,pose)
        if pose in HOMES:
            check_camera(a,read(root/"Homes"/(pose+".json")),pose)
        pair=[]
        for control in (True,False):
            path=shot(root,pose,control)
            if not control and path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Old plant view "+pose)
            if valid:
                valid(path,(1920,1080))
            with Image.open(path) as img:
                pair.append(np.array(img.convert("RGB"),np.int16))
        changed[pose]=int((np.max(np.abs(pair[0]-pair[1]),axis=2)>20).sum())
        if changed[pose]<(8000 if pose in DETAIL else 200):
            raise ValueError("No visible cover change "+pose)
    print("PASS plant trials, equal scatter, 21 camera pairs",changed)
    return changed


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
