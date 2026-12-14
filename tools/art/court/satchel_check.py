"""Verify the common parent in the live private roster, both wearers and both skies."""
import argparse,json,re
import numpy as np
from satchel_project import WORK,ROOT,REPORT,HERE,verify,read,digest,base
import twill_check as old
from twill_check import (SCENARIO,CMD,BAD,signature,assignment,early_camera,compare,photo,
                         tone,markings,select_mask,verify_timing,cameras,repeat_check)
from twill_read import AREAS,values

STILLS=WORK/"Stills"
REVIEW=WORK/"review.json"
CLOSE=read(HERE/"satchel_views.json")
SETS=("Follow","FollowSun","Cloud","Sun","PlainCloud","PlainSun","Close","CloseSun","Uniform","Repeat")
BANDS={"back":np.s_[540:700,1290:1495],"seam":np.s_[550:660,480:700]}


def frames(mode,take,valid,reference=None):
    follow=take.startswith("Follow")
    views=CLOSE if follow else cameras(take)
    root=ROOT if mode=="Mend" else base.ROOT.parent/mode
    folder=STILLS/take/mode
    paths=dict(report=root/"bindings.json",runtime=root/"Trial/Binaries/Win64/UnrealEditor-Contention.dll",
               views=HERE/("satchel_views.json" if follow else "wardrobe_views.json"),
               sky=HERE/"daylight.json",script=HERE/"satchel.ps1")
    for k,p in paths.items():
        if signature(STILLS/take,mode,k)!=digest(p):raise ValueError(("Check stamps",mode,take,k))
    log=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "usage: Contention." in log or "Battle view done:" not in log or SCENARIO not in log
        or "-UseFixedTimeStep" not in log or "-FPS=30" not in log or "LogExit: Exiting." not in log
        or log.count("taken with size: 1920 x 1080")!=len(views)):raise ValueError(folder)
    roster=assignment(log,"Uniform" if take=="Uniform" else "Personal")
    if roster!=read(old.PICK)["roster"]:raise ValueError("Different people")
    verify_timing(log)
    shots=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if shots!=[str(369+90*n) for n in range(len(views))]:raise ValueError("Shot frames")
    sky=read(paths["sky"])
    key="sun" if take.endswith("Sun") else "cloud"
    if re.findall(CMD+r"LightRig ([^\r\n]+)",log)!=["overcast",sky[key]+" "+sky["Village"][key]]:
        raise ValueError("Daylight")
    if re.findall(CMD+r"SoldierTint (\d)",log)!=["0"]+[str(int(k.endswith("Tint"))) for k in views]:
        raise ValueError("Overlay")
    if re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(views):raise ValueError("Views")
    group={}
    for i,k in enumerate(views,1):
        img=folder/f"{mode}_{i:02}_{k}.png"
        pose=folder/(k+".json")
        if not paths["report"].stat().st_mtime_ns<pose.stat().st_mtime_ns<=img.stat().st_mtime_ns:
            raise ValueError("Stale frame")
        valid(img,(1920,1080))
        meta=read(pose)
        early_camera(k,meta,meta if reference is None else reference[k][1],views,key=="sun")
        group[k]=(img,meta)
    return group


def band_pixels(view):
    r,g,b=np.moveaxis(view.astype(np.int16),-1,0)
    return (r>65)&(r>1.55*g)&(r>1.6*b)


def cloth(probe,prior,now,k):
    mask=select_mask(probe,1)
    if mask.sum()<10000:raise ValueError(("Missing high bag",k))
    result=dict(source=tone(prior,mask),revised=tone(now,mask))
    if k in BANDS:
        bands=[band_pixels(a[BANDS[k]]) for a in (prior,now)]
        if bands[0].sum()<1000:raise ValueError("Missing tape")
        result["red"]=round(float((bands[0]&bands[1]).sum()/bands[0].sum()),4)
    return result


def contrast(prior,current,sky,h,high):
    # Hold the first wearer's original samples constant. Measure the second one separately.
    x,y,r=({40:(579,391,40),90:(594,433,18)} if high else AREAS)[h]
    mask=np.ones((2*r,4*r),bool)
    pairs={}
    for prefix,tag in (("Plain","Plain"),("","Tint")):
        def crop(views):
            return photo(views[prefix+sky][f"edp{h}"+tag])[y-r:y+r,x-2*r:x+2*r].astype(np.int16)
        reference=crop(prior["Reference"])
        before,after=crop(prior["Dyed"]),crop(current)
        mask &= np.abs(reference-(after if high else before)).max(axis=2)>22
        pairs[tag]=(before,after)
    if mask.sum()<25 or mask[:,:r].any() or mask[:,-r:].any():raise ValueError(("Check grass",sky,h,high))
    result=dict(pixels=int(mask.sum()))
    for tag,versions in pairs.items():
        def measure(view):
            grass=np.concatenate((view[:,:r],view[:,-r:]),axis=1).reshape(-1,3)
            return np.round(values(view[mask])-values(grass),1).tolist()
        result[tag]=[measure(view) for view in versions]
    return result


def check_log(path,phrase):
    body=path.read_text(encoding="utf-8-sig")
    if phrase not in body or re.search(BAD,body) or "LogExit: Exiting." not in body:raise ValueError(path)


def inspect(summary):
    repeat_check(summary)
    if max(r["over22"] for r in summary["repeat"].values())>250:raise ValueError("Unstable relaunch")
    if set(summary["cloth"])!={"Follow","FollowSun"}:raise ValueError("Missing daylight")
    for label,views in summary["cloth"].items():
        if set(views)!=set(CLOSE):raise ValueError("Missing views")
        for k,v in views.items():
            before=v["source"]["luma"][1]
            after=v["revised"]["luma"][1]
            if (after<35 or after>before-45 or v["source"]["pixels"]<10000 or
                (k in BANDS and v["red"]<.93)):raise ValueError(("Check fabric or red bands",label,k,v))
    if set(summary["first"])!=set(old.TAKES):raise ValueError("First pack daylight")
    if set(summary["unchanged"])!={k for k in cameras("Cloud") if k.startswith("adc")}:
        raise ValueError("Missing control group")
    if set(summary["contrast"])!={"Sun40","Sun90","Cloud40","Cloud90"}:raise ValueError("Missing game height")
    for label,r in summary["first"].items():
        if (r["luma"][1]<35 or r["luma"][1]>160 or r["red"]<.93):raise ValueError(("First pack",label,r))
    for k,r in summary["unchanged"].items():
        if r["over22"]>250:raise ValueError(("Check ADC",k,r))
    for key,pair in summary["contrast"].items():
        if set(pair)!={"low","high"}:raise ValueError(("Missing soldier",key))
        for result in pair.values():
            if result["pixels"]<25:raise ValueError(("Check shared pixels",key))
    light=summary["contrast"]["Sun40"]["low"]
    if light["Plain"][0][0]!=-3.2:raise ValueError("Recheck prior grass sample")
    for mode in ("Plain","Tint"):
        if light[mode][1][0]>=light[mode][0][0]-5:raise ValueError("Review sunlit field")


def calculate(prior,current,extras):
    result=dict(on={},repeat={},cloth={},first={},unchanged={},contrast={})
    for take in ("Follow","FollowSun"):
        result["cloth"][take]={k:cloth(photo(extras["Trace"]["Follow"][k]),photo(extras["Dyed"][take][k]),
            photo(current[take][k]),k) for k in CLOSE}
    for k,frame in current["Cloud"].items():
        new=photo(frame)
        for slot,scene in (("on","Uniform"),("repeat","Repeat")):
            result[slot][k]=compare(new,photo(current[scene][k]))
        if k.startswith("adc"):
            result["unchanged"][k]=compare(new,photo(prior["Dyed"]["Cloud"][k]))
    for s in old.TAKES:
        key="Close" if s.startswith("Close") else "Cloud"
        crop=old.CROPS[key]
        trace=photo(prior["Trace"][key]["edpPass"])
        new=photo(current[s]["edpPass"])
        bands=markings(photo(prior["Reference"][s]["edpPass"]),new,key)
        sample=tone(new[crop],select_mask(trace[crop],0))
        result["first"][s]=dict(**sample,red=min(r["retained"] for r in bands))
    for sky in ("Sun","Cloud"):
        for h in (40,90):
            result["contrast"][sky+str(h)]={k:contrast(prior,current,sky,h,k=="high") for k in ("low","high")}
    return result


def review(valid,full=False,save=False):
    verify(full=full)
    check_log(ROOT/"Import.log","Verified second EDP canvas")
    if (ROOT/"Refresh.log").is_file():check_log(ROOT/"Refresh.log","Verified new canvas code")
    prior=old.review(valid,full=full)
    extras={"Trace":{"Follow":frames("Trace","Follow",valid)}}
    extras["Dyed"]={s:frames("Dyed",s,valid) for s in ("Follow","FollowSun")}
    current={}
    for s in SETS:
        source=extras["Dyed"][s] if s.startswith("Follow") else prior["Dyed"][s]
        current[s]=frames("Mend",s,valid,source)
    for k,(_,meta) in extras["Trace"]["Follow"].items():
        early_camera(k,meta,current["Follow"][k][1],CLOSE)
    record=dict(inputs=digest(REPORT),previous=digest(old.REVIEW),
                images={m:{s:{k:digest(v[0]) for k,v in g.items()} for s,g in row.items()}
                        for m,row in dict(**extras,Mend=current).items()})
    if save:
        result=calculate(prior,current,extras)
        print("High bag",[(s,k,v["source"]["luma"][1],v["revised"]["luma"][1],v.get("red")) for s,t in result["cloth"].items() for k,v in t.items()])
        print("Low bag",result["first"])
        print("Separation",result["contrast"])
        print("Relaunch",[(k,v["over22"],result["repeat"][k]["over22"]) for k,v in result["on"].items()])
        inspect(result)
        REVIEW.write_text(json.dumps(dict(record=record,results=result),indent=1))
    else:
        saved=read(REVIEW)
        if record!=saved["record"]:raise ValueError("Stale satchel review")
        inspect(saved["results"])
    return {"Dyed":current,"Reference":dict(prior["Reference"],**extras["Dyed"])}


if __name__=="__main__":
    from gallery import valid
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true")
    review(valid,full=p.parse_args().full,save=True)
