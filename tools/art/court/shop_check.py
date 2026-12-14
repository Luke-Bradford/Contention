"""Matched Battle cameras, shop materials and the unchanged surrounding village."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
from field_snapshot import ROOT,CORE,FIELD
from field_check import read,signature
from home_check import check_camera
from grove_check import counts,ERROR
from shop_project import WORK,COPY,BUILD,NAME,ASSET,LIGHT,DAMAGE,verify,digest
from shop_plan import Shop,PIVOT,GRADE
import shop_panes
import json

DETAIL=("corner","facade","entrance","aisle","upper","south","loading","store","roof",
        "approach","street","driveway","rear","display")
HIGH=tuple(f"{area}{h}" for area in ("shop","road") for h in (40,90,150))
POSES=DETAIL+HIGH+("cornerSun","facadeSun","aisleSun","loadingSun")
SLOTS={"Render","Cement","Paint","Metal","Glass","Wood","Cloth","Felt","Brick"}
STATES=("whole","broken","restored")
ANGLES=("pane","pavement","facade","shop40")


def shot(root,key,control=False):
    prefix="Control" if control else "Shop"
    return root/"Shop"/("Control" if control else "")/f"{prefix}_{POSES.index(key)+1:02}_{key}.png"


def glass(root,state,pose):
    ordinal=STATES.index(state)*len(ANGLES)+ANGLES.index(pose)+1
    return root/"Shop"/"Glass"/f"Glass_{ordinal:02}_{state}_{pose}.png"


def model(spec,actual,name=NAME):
    slots=spec["slots"]
    if (spec["plan"]!=json.loads(json.dumps(Shop().describe())) or spec["pivot_m"]!=[0,0,0]
        or spec["units"]!="metres" or spec["name"]!=name or actual["asset"]!="/Game/Environment/Buildings/Meshes/"+name+"."+name
        or actual["nanite"] or actual["triangles"]!=spec["triangles"] or not 38000<spec["triangles"]<150000
        or actual["slots"]!=slots or set(slots)!=SLOTS or len(slots)!=len(SLOTS)
        or len(spec["openings"])!=24 or len(set(spec["openings"].values()))!=24
        or actual["materials"]!=[f"/Game/Bench/Field/Shop/M_Grocer_{s}.M_Grocer_{s}" for s in slots]):
        raise ValueError("Unexpected shop layout or materials")
    lo,hi=np.array(spec["bounds"])
    np.testing.assert_allclose([actual["min_cm"],actual["max_cm"]],
             np.array([[lo[0],-hi[1],lo[2]],[hi[0],-lo[1],hi[2]]])*100,atol=.1,rtol=0)
    margin=np.r_[-lo[:2]-PIVOT,hi[:2]+PIVOT-[18,14]]
    if (spec["ground_m"]!=GRADE or np.min(margin)<-.25 or np.max(margin)>2.
        or abs(lo[2])>.1 or hi[2]-GRADE>10.4):
        raise ValueError("Shop no longer fits the plot")


def bindings():
    sources=read(WORK/"sources.json")
    must={str(COPY/ASSET),str(WORK/"bindings.json"),str(BUILD/(NAME+".fbx")),
          str(BUILD/"shop_panes.json"),
          str(COPY/DAMAGE),str(WORK/"light.json"),str(BUILD/(LIGHT+".fbx")),str(BUILD/"shop_glass.json"),
          str(BUILD/"shop_cavity.png"),str(BUILD/"shop.json"),str(BUILD/"shop_weather.json")}
    if (not must.issubset(sources) or signature(WORK,"","capture")!=digest(WORK/"sources.json")
        or digest(WORK/"Stock"/Path(ASSET).name)!=read(WORK/"copy.json")[ASSET][0]):
        raise ValueError("Check the signed shop or stock mesh")
    for path,sha in sources.items():
        if digest(Path(path))!=sha:
            raise ValueError("Shop changed after import "+path)
    log=(WORK/"Import.log").read_text(errors="replace")
    if re.search(ERROR,log) or "Imported village shop" not in log:
        raise ValueError("Inspect shop import")
    base=read(BUILD/(NAME+".json"))
    state=read(BUILD/(LIGHT+".json"))
    panes=read(BUILD/"shop_panes.json")
    if (panes["source"]!=digest(BUILD/(NAME+".blend")) or
        panes["light_state"]!=shop_panes.check(panes["sheets"])):
        raise ValueError("Check saved glazing identities")
    model(base,read(WORK/"bindings.json"))
    model(state,read(WORK/"light.json"),LIGHT)
    change=state["change"]
    if (any(base[k]!=state[k] for k in ("bounds","openings","slots","plan","linen"))
        or change["opening"]!=3 or change["removed"]["pane"]!=2
        or change["retained"]+sum(change["removed"].values())!=base["triangles"]
        or change["retained"]+change["added"]!=state["triangles"]):
        raise ValueError("Unexpected change to shop")


def check_pane(whole,broken,restored):
    def regions(frame):
        d=np.max(np.abs(frame.astype(np.int16)-whole),axis=-1)>16
        return [round(float(x.mean()),5) for x in
                (d[190:835,710:1210],d[190:790,180:607],d[190:790,1313:1740])]
    a,b=regions(broken),regions(restored)
    if a[0]<.03 or max(a[1:]+b)>.035 or a[0]<max(a[1:]+b)*4:
        raise ValueError("Check the broken display and neighbouring panes "+str((a,b)))
    return a,b


def check_pavement(whole,broken,restored):
    # Exclude the bottom rail and sill. A sunken model hid all the loose
    # fruit and fragments here while still passing the window comparison.
    def count(frame):
        delta=np.abs(frame[650:1040,480:1570].astype(np.int16)-whole[650:1040,480:1570])
        return int((delta.max(axis=2)>18).sum())
    changes,remaining=count(broken),count(restored)
    if changes<3500 or remaining>changes*.15:
        raise ValueError("Check ground clearance of the display debris "+str((changes,remaining)))
    return changes,remaining


def inspect_glass(root,valid):
    work=root/"Shop"
    folder=work/"Glass"
    log=(folder/"Glass.log").read_text(errors="replace")
    if (any(signature(folder,"",key)!=signature(work,"",key) for key in ("runtime","game","capture"))
        or re.search(ERROR,log) or log.count("taken with size: 1920 x 1080")!=len(ANGLES)*len(STATES)):
        raise ValueError("Unexpected glass session")
    sequence=re.findall(r"building village_shop \(shop, 2 floors, state (\d)\): ([^\r\n]+)",log)
    intact=("0","run-20 model")
    if sequence!=[intact,("1","authored model "+LIGHT),intact]:
        raise ValueError("Check the shop states "+str(sequence))
    for pose in ANGLES:
        frames=[]
        cam=read(folder/("whole_"+pose+".json"))
        if pose in ("facade","shop40"):
            check_camera(cam,read(work/(pose+".json")),"barn40" if pose=="shop40" else pose)
        for state in STATES:
            check_camera(cam,read(folder/(state+"_"+pose+".json")),"barn40" if pose=="shop40" else pose)
            path=glass(root,state,pose)
            if path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Stale state capture "+str(path))
            if valid:
                valid(path,(1920,1080))
            if pose in ("pane","pavement"):
                with Image.open(path) as img:
                    frames.append(np.array(img.convert("RGB"),np.int16))
        if pose=="pane":
            print("PASS display window change and return",check_pane(*frames))
        elif pose=="pavement":
            print("PASS pavement debris and return",check_pavement(*frames))


def compare(key,old,new):
    delta=np.abs(new-old).max(axis=2)
    # The shop is centred in the game cameras and very small in the driveway.
    if key.startswith("shop") and key in HIGH:
        zone=delta[390:690,713:1207]
    elif key=="driveway":
        zone=delta[0:340,681:1536]
    else:
        zone=delta[64:1000,100:1820]
    changed=int((zone>18).sum())
    limit=2000 if key in HIGH else 15000
    if changed<limit:
        raise ValueError(f"Check visibility at {key}, only {changed} pixels differ")
    return changed


def check(root=FIELD,valid=None):
    verify()
    bindings()
    buildings={f["id"] for f in read(ROOT/CORE[4])["features"] if f["type"]=="building"}
    work=root/"Shop"
    runtime=read(work/"runtime.json")["signatures"]
    populations=[]
    for stage,folder in (("Control",work/"Control"),("Shop",work)):
        log=(folder/(stage+".log")).read_text(errors="replace")
        populations.append(counts(log,buildings))
        if log.count("taken with size: 1920 x 1080")!=len(POSES):
            raise ValueError("Unexpected capture count")
        for label,k in (("runtime",CORE[3]),("game",CORE[-1])):
            if signature(folder,"",label)!=runtime[k]:
                raise ValueError("Mismatched "+label+" "+stage)
    if populations[0]!=populations[1]:
        raise ValueError("Dressing counts changed")
    results={}
    for key in POSES:
        cam=read(work/(key+".json"))
        pose="barn"+re.search(r"\d+$",key).group() if key in HIGH else key
        check_camera(cam,read(work/"Control"/(key+".json")),pose)
        if key.endswith("Sun"):
            base=read(work/(key[:-3]+".json"))
            check_camera(dict(base,light_preset="lowsun",ev100=12.45),cam,key)
        pair=[]
        for stock in (True,False):
            path=shot(root,key,stock)
            if not stock and path.stat().st_mtime_ns<(work/"sources.json").stat().st_mtime_ns:
                raise ValueError("Stale capture "+key)
            if valid:
                valid(path,(1920,1080))
            with Image.open(path) as img:
                pair.append(np.array(img.convert("RGB"),np.int16))
        results[key]=compare(key,*pair)
    print("PASS 24 matched shop cameras",results)
    inspect_glass(root,valid)
    return results


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
