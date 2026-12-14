"""Check the private role diagnostic, fabric isolation, team tape and repeated roster."""
import argparse,json,re
import numpy as np
import twill_project as trial
import twill_dye as dye
import wardrobe_check as previous
from twill_trace import STILLS,poses,select_mask,CROPS,check_log
from twill_project import WORK,ORIGINAL,HERE,read,digest,PICK
from wardrobe_check import SCENARIO,CMD,BAD,signature,assignment,early_camera,compare,photo,inspect as repeat_check

TAKES=("Cloud","Close","Sun","CloseSun")
REVIEW=WORK/"review.json"


PLAIN=("PlainCloud","PlainSun")


def cameras(take):
    if take not in PLAIN:return poses(take)
    return {k.replace("Tint","Plain"):v for k,v in poses(take).items() if re.match("edp(40|90)",k)}


def verify_timing(log):
    stamps=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if stamps[:4]!=["369","459","549","639"]:raise ValueError("Game views must match the overlay frames")


def checked(mode,take,valid):
    if mode=="Reference" and take=="Cloud":
        verify_timing((previous.STILLS/"Personal/Personal.log").read_text(encoding="utf-8-sig"))
        return previous.frames("Personal",valid)
    folder=STILLS/take
    root=folder/mode
    report=WORK/mode/"bindings.json"
    views=cameras(take)
    logpath=root/(mode+".log")
    log=logpath.read_text(encoding="utf-8-sig")
    verify_timing(log)
    if mode=="Dyed" or take in PLAIN:
        launcher="twill_height.ps1" if take in PLAIN else "twill_render.ps1"
        paths=dict(script=HERE/launcher,report=report,views=HERE/"wardrobe_views.json",
                   sky=HERE/"daylight.json",runtime=WORK/mode/"Trial/Binaries/Win64/UnrealEditor-Contention.dll")
        if any(signature(folder,mode,k)!=digest(path) for k,path in paths.items()):raise ValueError("Stale runs")
        if mode=="Dyed":
            imported=(dye.ROOT/"Import.log").read_text(encoding="utf-8-sig")
            if re.search(BAD,imported) or "Verified the single EDP dye parent" not in imported:
                raise ValueError("Check EDP parent")
        if (re.search(BAD,log) or "usage: Contention." in log or SCENARIO not in log or
            "Battle view done:" not in log or "LogExit: Exiting." not in log or
            "-UseFixedTimeStep" not in log or "-FPS=30" not in log or
            log.count("taken with size: 1920 x 1080")!=len(views)):raise ValueError(logpath)
        roster=assignment(log,"Uniform" if take=="Uniform" else "Personal")
    else:
        roster=check_log(mode,take)
    sky=read(HERE/"daylight.json")
    k="sun" if take.endswith("Sun") else "cloud"
    if re.findall(CMD+r"LightRig ([^\r\n]+)",log)!=["overcast",sky[k]+" "+sky["Village"][k]]:
        raise ValueError("Check illumination")
    if re.findall(CMD+r"SoldierTint (\d)",log)!=["0"]+["1" if v.endswith("Tint") else "0" for v in views]:
        raise ValueError("Check overlays")
    if re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(views):raise ValueError("Camera order")
    result={}
    for i,v in enumerate(views,1):
        img=root/f"{mode}_{i:02}_{v}.png"
        info=root/(v+".json")
        if not report.stat().st_mtime_ns<info.stat().st_mtime_ns<=img.stat().st_mtime_ns:
            raise ValueError("Old view "+v)
        valid(img,(1920,1080))
        meta=read(info)
        early_camera(v,meta,meta,views,take.endswith("Sun"))
        result[v]=(img,meta)
    return roster,result


def tape(rgb):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return (r>140)&(r>g*1.6)&(r>b*1.7)


def tone(image,mask):
    samples=image[mask]
    if len(samples)<1000:raise ValueError("Need a full fabric sample")
    light=samples.astype(float)@np.array([.2126,.7152,.0722])
    return dict(pixels=len(light),luma=np.round(np.percentile(light,[10,50,90]),1).tolist(),
                rgb=np.round(np.median(samples,axis=0),1).tolist())


BANDS={"Cloud":(np.s_[414:495,1409:1500],np.s_[556:653,1310:1490]),
       "Close":(np.s_[400:535,1190:1410],np.s_[804:1034,891:1386])}


def markings(old,new,key):
    result=[]
    for sl in BANDS[key]:
        before=tape(old[sl])
        after=tape(new[sl])
        if before.sum()<100:raise ValueError("Check the red band")
        result.append(dict(red=int(before.sum()),retained=round(float((after&before).sum()/before.sum()),4)))
    return result


def patch(trace,old,bag,new,take):
    key="Close" if take.startswith("Close") else "Cloud"
    sl=CROPS[key]
    mask=select_mask(trace[sl],0)
    # Red pixels on the older suit provide an independent check of the leg and arm markings.
    bands=markings(old,new,key)
    return dict(source=tone(old[sl],mask),canvas=tone(bag[sl],mask),revised=tone(new[sl],mask),
                clothImpact=compare(bag[sl],new[sl],mask),bands=bands,
                redRetained=min(v["retained"] for v in bands))


def shared_pixels(groups,sky,height):
    masks=[]
    for take,suffix in ((sky,"Tint"),("Plain"+sky,"Plain")):
        k=f"edp{height}{suffix}"
        a,b=[photo(groups[m][take][k]).astype(np.int16) for m in ("Reference","Dyed")]
        masks.append(np.abs(a-b).max(axis=2)>22)
    return int((masks[0]&masks[1]).sum())


def inspect(report):
    repeat_check(report)
    if set(report["patch"])!=set(TAKES):raise ValueError("Missing sky or frame")
    for k,row in report["patch"].items():
        old=row["source"]["luma"][1]
        current=row["revised"]["luma"][1]
        if (current>=old-35 or current<42 or row["redRetained"]<.93
            or abs(row["canvas"]["luma"][1]-current)>9):
            raise ValueError(("Inspect pack and markings",k,row))
    for take in (*TAKES,*PLAIN):
        diff=report["treatment"][take]
        if set(diff)!=set(cameras(take)):raise ValueError("Missing poses")
        if take in (*PLAIN,"Cloud","Sun"):
            for height in (40,90):
                label=f"edp{height}"+("Plain" if take in PLAIN else "Tint")
                if diff[label]["over22"]<30:raise ValueError(("Check target in frame",take,label))
        for k,d in diff.items():
            if k.startswith("adc") and d["over22"]>250:raise ValueError(("Changed ADC",k,d))
            if k=="edpPass" and d["over22"]<4000:raise ValueError("Check the foreground EDP")
    for sky in ("Cloud","Sun"):
        for h in (40,90):
            same=report["overlap"][sky][f"edp{h}"]
            a=report["treatment"][sky][f"edp{h}Tint"]["over22"]
            b=report["treatment"]["Plain"+sky][f"edp{h}Plain"]["over22"]
            if not .7*max(a,b)<=same<=min(a,b):raise ValueError(("Recheck overlay target",sky,h))
    if any(r["over22"]>250 for r in report["repeat"].values()):raise ValueError("Different relaunch")


def review(valid,full=False,save=False):
    for mode in ("Trace","Reference","Fabric"):
        trial.verify(mode,full=full)
    dye.verify(full=full)
    groups={}
    roster=read(PICK)["roster"]
    for mode,takes in (("Reference",(*TAKES,*PLAIN)),("Fabric",TAKES),("Trace",("Cloud","Close")),
                       ("Dyed",(*TAKES,*PLAIN,"Uniform","Repeat"))):
        group=groups[mode]={}
        for take in takes:
            tested,group[take]=checked(mode,take,valid)
            if roster!=tested:raise ValueError("Changed assignment")
    record=dict(roster=roster,selection=digest(PICK),bindings={m:digest(WORK/m/"bindings.json") for m in groups},
        images={m:{s:{k:digest(v[0]) for k,v in g.items()} for s,g in row.items()} for m,row in groups.items()})
    for m,row in groups.items():
        for take,group in row.items():
            sky=take.removeprefix("Plain")
            sample=groups["Reference"][sky if sky in TAKES else "Cloud"]
            for k,v in group.items():
                target=k.replace("Plain","Tint")
                early_camera(k,v[1],sample[target][1],cameras(take),take.endswith("Sun"))
    if save:
        result=dict(record=record,on={},repeat={},patch={},treatment={})
        for take in (*TAKES,*PLAIN):
            comparison=result["treatment"][take]={}
            for k in cameras(take):
                old=photo(groups["Reference"][take][k])
                new=photo(groups["Dyed"][take][k])
                comparison[k]=compare(old,new)
                if take=="Cloud":
                    for metric,kind in (("on","Uniform"),("repeat","Repeat")):
                        result[metric][k]=compare(new,photo(groups["Dyed"][kind][k]))
                if k=="edpPass":
                    key=take.removesuffix("Sun") or "Cloud"
                    result["patch"][take]=patch(photo(groups["Trace"][key][k]),old,
                                                 photo(groups["Fabric"][take][k]),new,take)
        result["overlap"]={s:{f"edp{h}":shared_pixels(groups,s,h) for h in (40,90)} for s in ("Cloud","Sun")}
        print("Same pixels in both overlay modes",result["overlap"])
        for k,r in result["patch"].items():
            print(k,[r[s]["luma"] for s in ("source","canvas","revised")],r["redRetained"],r["clothImpact"]["p95"])
        print("On vs repeat",[(k,v["over22"],result["repeat"][k]["over22"]) for k,v in result["on"].items()])
        inspect(result)
        REVIEW.write_text(json.dumps(result,indent=1))
    else:
        result=read(REVIEW)
        if result["record"]!=record:raise ValueError("Check fabrics before publication")
        inspect(result)
    return groups


if __name__=="__main__":
    from gallery import valid
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true")
    review(valid,p.parse_args().full,True)
