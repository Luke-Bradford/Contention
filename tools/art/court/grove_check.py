"""Check tree size, names, bindings, placement counts, matched camera runs and visibility."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_snapshot import FIELD,ROOT,CORE,digest
from field_check import read,signature
from field_kit import stable_hash
from home_check import check_camera,drawn
from verge_check import POSES as VERGE,ERROR,quantities
from grove_project import MODELS,WORK,COPY,DEST,FOLDER,BUILD,verify

CLOSE=("crown","bole","byCottage","lane","yardSouth","yardEast","yardNorth","fringe","overWood","westWood")
HIGH=("wood40","wood90","wood150")
SUN=("crownSun","byCottageSun","overWoodSun")
POSES=CLOSE+HIGH+VERGE+SUN
PAIRS=tuple(side+key for side in ("north","east") for key in ("w3","e4","w1","e2"))+("northw3Sun","northe4Sun")


def yard_picks(game,seed):
    # Mirror the dressing plan's per-tree draw for inspection only. The next
    # random sample sets yaw. No reveal of one tree affects the neighbouring draw.
    def advance(value):
        return (value*196314165+907633515)&0xffffffff
    result={}
    for t in game["trees"]:
        if t["asset"]=="tree_pine_yard":
            first=advance(stable_hash(t["id"],seed))
            slot=(first>>9)*3//8388608
            yaw=round((advance(first)>>9)*360/8388608,1)
            result[t["id"]]=[slot,yaw]
    return result


def shot(root,pose,control=False):
    if pose in PAIRS:
        if control:
            raise ValueError("Yard portraits show the new trees")
        return root/"Grove"/"Pair"/f"GroveLine_{PAIRS.index(pose)+1:02}_{pose}.png"
    prefix="GroveControl" if control else "Grove"
    return root/"Grove"/("Control" if control else "")/f"{prefix}_{POSES.index(pose)+1:02}_{pose}.png"


def model(name,spec,orig,actual):
    if (orig["asset"]!=actual["asset"] or actual["asset"]!="/Game/Environment/Dressing/Meshes/"+name+"."+name
        or spec["stock"]!=orig["sha"] or spec["pivot_m"]!=[0,0,0] or actual["nanite"]
        or actual["slots"]!=["Bole","Needles"] or actual["materials"]!=[
            f"/Game/Bench/Field/Grove/M_Pine{k}.M_Pine{k}" for k in ("Bark","Needles")]
        or actual["triangles"]!=spec["triangles"] or spec["triangles"]!=sum(spec["parts"].values())):
        raise ValueError("Incorrect tree asset "+name)
    lo,hi=np.array(spec["bounds"])*100
    np.testing.assert_allclose([actual["min_cm"],actual["max_cm"]],
         [[lo[0],-hi[1],lo[2]],[hi[0],-lo[1],hi[2]]],atol=.1,rtol=0)
    for key in ("min_cm","max_cm"):
        if abs(actual[key][2]-orig[key][2])>.1:
            raise ValueError("Review ground or top "+name)


def bindings():
    sources=read(WORK/"sources.json")
    names={Path(p).name for p in sources}
    required={"pine_growth.py","pine_needles.py","export_grove.py","import_grove.py","WinterPine.png",
              "M_PineBark.uasset","M_PineNeedles.uasset","T_Pine.uasset","bindings.json","stock.json"}
    if not required<=names or signature(WORK,"","capture")!=digest(WORK/"sources.json"):
        raise ValueError("Check capture against imported pine sources")
    manifest=read(Path(__file__).with_name("pine_materials.json"))
    bark={Path(p).name:sha for p,sha in sources.items() if Path(p).suffix.lower()==".jpg"}
    if manifest["licence"]!="CC0-1.0" or bark!=manifest["files"]:
        raise ValueError("Verify bark inputs")
    for src,sha in sources.items():
        if digest(Path(src))!=sha:
            raise ValueError("Pine source or package changed "+src)
    for filename,text in (("Survey","Measured pine models"),("Import","Imported pine models")):
        msg=(WORK/(filename+".log")).read_text(errors="replace")
        if text not in msg or re.search(ERROR,msg):
            raise ValueError("Inspect "+filename+".log")
    index=read(WORK/"copy.json")
    models=read(WORK/"bindings.json")
    originals=read(WORK/"stock.json")
    for name in MODELS:
        path=FOLDER+"/"+name+".uasset"
        stock=originals[name]
        if (str(COPY/path) not in sources or stock["sha"]!=index[path][0]
                or digest(WORK/"Stock"/(name+".uasset"))!=stock["sha"]):
            raise ValueError("Missing pine comparison "+name)
        model(name,read(BUILD/(name+".json")),stock,models[name])


def counts(text,buildings,portraits=False,overcast_only=False):
    must=("Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)",
          "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)",
          "LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45",
          "LightRig lowsun pitch=-27 yaw=59 sky=4 angle=1.8 ev=12.45",
          "LightRig lowsun pitch=-27 yaw=132 sky=4 angle=1.8 ev=12.45","Battle view done:")
    if overcast_only:
        must=tuple(item for item in must if "LightRig lowsun" not in item)
    elif portraits:
        must=tuple(item for item in must if "yaw=59" not in item)
    if (any(item not in text for item in must) or re.search(ERROR,text)
        or drawn(text,False,buildings)!=13 or "dressing mesh tree_pine" in text):
        raise ValueError("Inspect pine scene")
    scatter=quantities(text)
    if (scatter[0].get("tree_pine"),scatter[0].get("tree_pine_yard"))!=(1468,4):
        raise ValueError("Pine populations changed")
    return scatter


def portrait_pose(t,side):
    dx,dy,yaw={"north":(.4,1.65,103.627),"east":(1.55,.72,155.084)}[side]
    x,y=t["at"]
    h=t["height_m"]
    return [x+dx*h,y+dy*h,.1+.32*h,5.,yaw,63.]


def portraits(root,valid,game,buildings,hashes,population):
    work=root/"Grove"/"Pair"
    if signature(work,"","capture")!=digest(work.parent/"sources.json"):
        raise ValueError("Yard portraits use different assets")
    text=(work/"GroveLine.log").read_text(errors="replace")
    if counts(text,buildings,True)!=population:
        raise ValueError("Yard population changed")
    for label,k in (("runtime",CORE[3]),("game","Config/DefaultGame.ini")):
        if signature(work,"",label)!=hashes[k]:
            raise ValueError("Yard executable changed")
    seen=set()
    for key in PAIRS:
        name=key.removesuffix("Sun")
        tree,=[t for t in game["trees"] if t["id"]=="tree_pine_"+name[-2:]]
        expected=portrait_pose(tree,name[:-2])
        cam=read(work/(key+".json"))
        check_camera(cam,cam,key)
        params=cam["eye_sim_m"]+[cam[k] for k in ("eye_z_m","pitch_deg","yaw_deg","fov_h_deg")]
        np.testing.assert_allclose(params,expected,atol=.0011,rtol=0)
        path=shot(root,key)
        if valid:
            valid(path,(1920,1080))
        if path.stat().st_mtime_ns<(work.parent/"sources.json").stat().st_mtime_ns:
            raise ValueError("Stale view "+key)
        seen.add(digest(path))
    if len(seen)!=len(PAIRS):
        raise ValueError("Repeated yard photograph")
    print("PASS four pine portraits from two bearings, matched low sun on repeated trees")


def check(root=FIELD,valid=None):
    verify()
    bindings()
    game=read(ROOT/CORE[4])
    buildings={f["id"] for f in game["features"] if f["type"]=="building"}
    plan=read(ROOT/CORE[5])
    actual=yard_picks(game,plan["seed"])
    if actual!={"tree_pine_w1":[1,319.5],"tree_pine_w3":[2,76.2],
                "tree_pine_e2":[0,207.8],"tree_pine_e4":[2,91.2]}:
        raise ValueError("Yard placement changed "+str(actual))
    work=root/"Grove"
    hashes=read(work/"runtime.json")["signatures"]
    population=[]
    for stage,folder in (("GroveControl",work/"Control"),("Grove",work)):
        text=(folder/(stage+".log")).read_text(errors="replace")
        population.append(counts(text,buildings))
        for label,k in (("runtime",CORE[3]),("game","Config/DefaultGame.ini")):
            if signature(folder,"",label)!=hashes[k]:
                raise ValueError("Runtime mismatch at "+stage)
    if population[0]!=population[1]:
        raise ValueError("Dressing counts changed")
    portraits(root,valid,game,buildings,hashes,population[0])
    result={}
    for key in POSES:
        a=read(work/(key+".json"))
        b=read(work/"Control"/(key+".json"))
        check_camera(a,b,key)
        if key in VERGE:
            check_camera(a,read(root/"Verge"/(key+".json")),key)
        if key in SUN:
            under_cloud=read(work/(key[:-3]+".json"))
            check_camera(dict(under_cloud,light_preset="lowsun",ev100=12.45),a,key)
        pair=[]
        for stock in (True,False):
            path=shot(root,key,stock)
            if not stock and path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Stale view "+key)
            if valid:
                valid(path,(1920,1080))
            if key not in VERGE or key in ("cottage40","cottage90","cottage150"):
                with Image.open(path) as img:
                    pair.append(np.array(img.convert("RGB"),np.int16))
        if pair:
            changed=np.max(np.abs(pair[0]-pair[1]),axis=2)>23
            roi=changed
            if key=="cottage40":
                roi=changed[:540,1160:1520]
            if key in ("byCottage","byCottageSun"):
                roi=changed[:550,1190:1810]
            result[key]=int(roi.sum())
            if result[key]<(180 if key in VERGE else 4000):
                raise ValueError("Inspect pine visibility "+key+" "+str(result[key]))
    print("PASS 37 matched pine views, four yards and 1468 woodland trees",result)
    return result


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
