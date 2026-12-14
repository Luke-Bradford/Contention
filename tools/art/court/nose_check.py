"""Matched exterior and cosmetic comparisons, including all three distance models."""
import json,re,sys
from PIL import Image
import numpy as np
from nose_project import HERE,WORK,BUILD,FLEET,read,digest,verify
import nose_identical
from fleet_check import (camera,same_camera,placement,counts,difference,CORE,staged,SCENARIO,
                         TITLES as OLD)

VIEWS=read(HERE/"nose_views.json")
TITLES=(OLD[0],"Cab details","Group at 40–150 m")
NEAR={"Shop":"group","Street":"road","Side":"quarter","Low sun":"groupSun"}
DETAILS={"Quarter":"quarter","Front":"front","Headlight":"lamp","Arch":"arch","Mirror":"mirror",
         "Glass":"inside","Street":"road","Sun":"quarterSun","Front in sun":"frontSun"}
FAR={"40 m":"game40","90 m":"game90","150 m":"game150","40 m · Sun":"game40Sun","90 m · Sun":"game90Sun"}
MODES=("Control","Trim","Identical")


def check_model(record,mode):
    m=record["model"]
    if (record["mode"]!=mode or record["state"]!="saved" or
        m["slots"]!=["ltv_vehicle","Interior","Glazing"]):
        raise ValueError("Check cab slots")
    plan=read(BUILD/"trim.json")
    old=mode=="Control"
    counts=[e["original" if old else "triangles"] for e in plan["models"]]
    if (m["levels"]!=[dict(tris=k,uv=5,sections=3,order=[0,1,2]) for k in counts] or
        not m["materials"][1].endswith(".M_TransportInterior" if old else ".M_Front")):
        raise ValueError("Check cab import")
    if not old:
        parent=read(WORK/"Control/model.json")["model"]
        if m["materials"][::2]!=parent["materials"][::2]:
            raise ValueError("Paint or windows changed")
    for i,(entry,wheels) in enumerate(zip(plan["models"],[24824,9160,1200],strict=True)):
        if (entry["wheels"]!=wheels or entry["original"]-sum(entry["removed"].values())+
            sum(entry["added"].values())!=entry["triangles"] or not entry["parts"]):
            raise ValueError("Check triangles on level "+str(i))


def capture(mode,valid,full=False):
    same=mode=="Identical"
    if same:
        nose_identical.verify(full=full)
    else:
        verify(mode,full=full)
    script="nose_identical.ps1" if same else "nose.ps1"
    check_model(read(WORK/mode/"model.json"),mode)
    return read_capture(WORK,mode,valid,script,"nose_views.json",VIEWS,"Nose")


def read_capture(work,mode,valid,runner,recipe_name,views,study,scenario=SCENARIO):
    same=mode=="Identical"
    previous="Control" if same else "Individual"
    placement(read(FLEET/previous/"fit.json")["actors"],previous)
    if not same:
        imp=(work/"Shots"/mode/"Import.log").read_text(encoding="utf-8-sig")
        if re.search(staged.ISSUES,imp) or f"Verified private {study} {mode}" not in imp:
            raise ValueError("Inspect import "+mode)
    return parked_frames(work,mode,valid,runner,recipe_name,views,scenario)


def parked_frames(work,mode,valid,runner,recipe_name,views,scenario):
    """Read captures after checking their placement and import records."""
    home=work/mode
    root=work/"Shots"
    folder=root/mode
    report=home/"model.json"
    recipe=HERE/recipe_name
    script=HERE/runner
    for k,path in (("report",report),("script",script),("runtime",home/"Trial"/CORE[3]),("views",recipe)):
        if staged.signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    if (re.findall(r"-ContentionAt [\d.]+ s: r.ForceLOD (-?\d+)",logs)!=["0","1","2","0","-1"] or
        re.search(staged.ISSUES,logs) or scenario not in logs or "LogExit: Exiting." not in logs or
        "Battle view done:" not in logs or logs.count("taken with size: 1920 x 1080")!=len(views) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(views)):
        raise ValueError("Inspect "+str(folder))
    files={}
    for i,key in enumerate(views,1):
        path=folder/f"{mode}_{i:02}_{key}.png"
        meta=folder/(key+".json")
        valid(path,(1920,1080))
        if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=report.stat().st_mtime_ns:
            raise ValueError("Stale "+str(path))
        cam=read(meta)
        camera(key,cam,views)
        files[key]=(path,cam)
    return files


def check_paint(image):
    # Fixed front camera in cloud. A white import can pass geometric and
    # difference checks. Probe the mirror, grille, bumper and lamp separately.
    def sample(x,y,w,h):
        return float(np.mean(image[y:y+h,x:x+w,:3]))
    mirror=sample(441,81,36,57)
    grille=sample(884,464,90,47)
    bumper=sample(430,744,74,45)
    glass=sample(405,495,77,56)
    if not (20<mirror<125 and 10<grille<66 and 35<bumper<148 and glass>grille+52):
        raise ValueError(("Verify front finishes",mirror,grille,bumper,glass))
    return [round(x,2) for x in (mirror,grille,bumper,glass)]


def bonnet_samples(frame,cam):
    """Sample a small patch ahead of the windscreen on each parked vehicle."""
    from math import cos,sin,radians
    from fleet_check import project,PARK
    row=[]
    for x,y,z,yaw in PARK:
        # project() adds 144 cm above the origin. Move along each actor's
        # forward axis in Unreal centimetres, independent of its parking angle.
        angle=radians(yaw)
        u,v,scale=project(cam,(x+190*cos(angle),y+190*sin(angle),z,yaw))
        i,j,r=round(u),round(v),round(.16*scale)
        if r<2 or i-r<0 or j-r<0 or i+r>frame.shape[1] or j+r>frame.shape[0]:
            raise ValueError("Bonnet outside view or too small")
        rgb=frame[j-r:j+r,i-r:i+r,:3]
        row.append(np.rint(rgb.mean(axis=(0,1))).astype(int).tolist())
    return row


def validate_paint(same,varied):
    # The fixed centre controls for illumination and the left vehicle
    # changes hue more than brightness. A cargo-only swap cannot pass.
    before=np.asarray(same,dtype=float)
    after=np.asarray(varied,dtype=float)
    if (before.shape!=(3,3) or after.shape!=(3,3) or
        not np.isfinite([before,after]).all()):
        raise ValueError("Expected three bonnet samples")
    delta=after-before
    if (abs(delta[1]).max()>3 or delta[0,1]-delta[0,0]<10 or
        delta[2].min()<15 or np.any(after[2]<=after[1])):
        raise ValueError(("Check paint variation",same,varied))


def paints(a,b):
    def read_patch(item):
        with Image.open(item[0]) as frame:
            return bonnet_samples(np.asarray(frame),item[1])
    values=[read_patch(s) for s in (a,b)]
    validate_paint(*values)
    return values


def validate_differences(values):
    if min(values["front"],values["mirror"],values["arch"],values["lamp"])<.008:
        raise ValueError("Expected the new cab in each close view")
    if max(values["repeat"],values["repeatControl"])>.01:
        raise ValueError("Check fixed camera")
    if not values["repeat"]<values["middle"]<.35 or not values["repeat"]<values["far"]<.45:
        raise ValueError("Check forced levels")


def records(valid,full=False):
    old,new,same=[capture(k,valid,full) for k in MODES]
    files={}
    for k in VIEWS:
        if not all(same_camera(old[k][1],s[k][1]) for s in (new,same)):
            raise ValueError("Camera mismatch "+k)
        files[k]=[digest(d[k][0]) for d in (old,new,same)]
    for group in (new,old,same):
        if not all(same_camera(group["close0"][1],group[k][1]) for k in ("close1","close2","repeat")):
            raise ValueError("Detail camera moved")
    def fraction(a,b):
        return round(float(difference(a[0],b[0]).mean()),6)
    with Image.open(new["front"][0]) as front:
        reads=check_paint(np.asarray(front))
    print("Metal, grille, bumper, lens",reads)
    results={k:fraction(old[k],new[k]) for k in ("front","mirror","arch","lamp","group","game40","game90","game150")}
    results.update(middle=fraction(new["close0"],new["close1"]),far=fraction(new["close0"],new["close2"]),
                   repeat=fraction(new["close0"],new["repeat"]),repeatControl=fraction(old["close0"],old["repeat"]))
    print("Image differences",results)
    validate_differences(results)
    samples={}
    for key in ("group","groupSun",*FAR.values()):
        samples[key]=counts(difference(new[key][0],same[key][0]),new[key][1],.83)
    print("Variation",samples)
    # In identical mode the same paints and load are used on all cabs.
    # Sample only matched regions with the same reference car in the middle.
    for label,(a,b,c) in samples.items():
        if min(a,c)<=10*max(b,1):raise ValueError("Check variation in "+label)
    shades={k:paints(same[k],new[k]) for k in samples}
    print("Bonnet RGB",shades)
    record=dict(images=files,results=results,samples=samples,paint=reads,shades=shades)
    saved=WORK/"review.json"
    if full:
        saved.write_text(json.dumps(record,indent=1))
    elif record!=read(saved):
        raise ValueError("Inspect the new views before publication")
    return old,new,same


def cards(valid,image):
    old,new,same=records(valid)
    def pair(i,views,note,prior=same):
        def pack(g):return {name:image(g[k][0]) for name,k in views.items()}
        return dict(name=TITLES[i],source="Private Battle · parked ADC models",note=note,
                    views=pack(new),installed=pack(prior),primary="Revised" if prior is old else "Varied",
                    baseline="Original" if prior is old else "Identical")
    return [pair(0,NEAR,"One cab, three finishes. The middle transport stays the same. Select Cab details for a closer look at the model."),
            pair(1,DETAILS,"Same paint and roof load. Compare the grille, lamp glass, bumper, mirrors and wheel arches on the green cab.",old),
            pair(2,FAR,"Look outside the village shop. Compare all three roof loads in overcast light and low sun.")]


def install(doc,items):
    units=doc["review"]["units"]
    names=[r["name"] for r in units]
    group=[r for r in names if r in set(OLD+TITLES)]
    i=names.index("Light transport")
    if ([r["name"] for r in items]!=list(TITLES) or group not in (list(OLD),list(TITLES))
        or names[i-len(group):i]!=group):
        raise ValueError("Transport grouping")
    units[i-len(group):i]=items


def publish():
    if (WORK.parent/"Rim/review.json").is_file():
        from rim_check import publish as wheels
        return wheels()
    from gallery import SITE,refresh_review,valid
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image)))


if __name__=="__main__":
    if sys.argv[1:]==["--publish"]:
        publish()
    elif len(sys.argv)==1:
        from gallery import valid
        records(valid,True)
    else:
        raise SystemExit("Audit then --publish")
