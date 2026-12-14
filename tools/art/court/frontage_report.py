"""Quantify changes from the two lighter meshes in the same private level at game height."""
import argparse
import json
import numpy as np
from PIL import Image
from frontage_battle import POSES,photographs,at_height,check_run,match,frame,signature
from frontage_far_check import WORK,ORIGINAL,TRIAL,BASE,HERE,SPECIAL,check,read,digest
from frontage_project import GABLE,HIP,BASE as BARE

SUN=("game90Sun","game40Sun","game150Sun","game90CarSun","game40CarSun","game150CarSun","game90ReturnSun")


def metrics(a,b,ground):
    # A low mean error over a whole frame can conceal a missing bush. Restrict
    # the comparison to pixels that either garden changed relative to bare terrain.
    def diff(x,y):
        return np.abs(x.astype(np.int16)-y.astype(np.int16)).max(2)
    full=diff(a,ground)>22
    low=diff(b,ground)>22
    changed=full|low
    delta=diff(a,b)[changed]
    if min(full.sum(),low.sum())<160:
        raise ValueError("Too little visible garden for a distance comparison")
    return dict(full=int(full.sum()),low=int(low.sum()),support=int(changed.sum()),
                mean=round(float(delta.mean()),3),p95=int(np.percentile(delta,95)),
                over_22_percent=round(100*float((delta>22).mean()),2))


def verify_imports():
    check(full=True)
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json") or
        signature(ORIGINAL,"","packages")!=digest(ORIGINAL/"packages.json")):
        raise ValueError("Recheck imports")


def sunlight():
    from gallery import valid
    verify_imports()
    root=WORK/"Sun"
    runs=dict(Frontage=BASE,Distance=TRIAL,Control=BARE)
    for mode,trial in runs.items():
        check_run(mode,trial,root,HERE/"frontage_sun.ps1",mesh=HIP,additional=(GABLE,),poses=SUN)
    plots=read(ORIGINAL/"survey.json")["houses"]
    results={}
    for key in SUN:
        pose=key.replace("Return","").replace("Car","")
        # The eye must agree with the published overcast shot at the same plot.
        original=key.replace("Return","").removesuffix("Sun")
        overcast=read(ORIGINAL/"Frontage"/(original+".json"))
        camera=read(root/"Frontage"/(key.replace("Return","")+".json"))
        np.testing.assert_allclose(camera["eye_world_cm"],overcast["eye_world_cm"],atol=.003,rtol=0)
        region=at_height(camera,plots[0 if "Car" in key else 1]["gate"])
        pixels={}
        for mode in runs:
            p=root/mode/(key+".json")
            match(pose,read(p),camera,{})
            file=frame(key,False,root,mode,SUN)
            if not (file.stat().st_mtime_ns>=p.stat().st_mtime_ns>=(WORK/"packages.json").stat().st_mtime_ns):
                raise ValueError("Old capture "+str(file))
            valid(file,(1920,1080))
            with Image.open(file) as im:
                pixels[mode]=np.asarray(im,dtype=np.int16)[region][:,:,:3].copy()
        results[key]=metrics(pixels["Frontage"],pixels["Distance"],pixels["Control"])
        if key=="game90Sun":
            first=pixels
        if key=="game90ReturnSun":
            for mode in ("Frontage","Distance"):
                results["repeat"+mode]=metrics(first[mode],pixels[mode],first["Control"])
    for key,stats in results.items():
        print(key,stats["over_22_percent"],stats["mean"],stats["p95"])
    (root/"measure.json").write_text(json.dumps(results,indent=1))


def measure():
    from gallery import valid
    verify_imports()
    check_run("Distance",TRIAL,WORK,HERE/"frontage_far.ps1",mesh=HIP,additional=(GABLE,),poses=POSES)
    for mode,path in (("Control",BARE),("Frontage",BASE)):
        check_run(mode,path,ORIGINAL,HERE/"frontage.ps1",mesh=HIP,additional=(GABLE,),poses=POSES)
    plots=read(ORIGINAL/"survey.json")["houses"]
    results={}
    for key in POSES:
        _,(high,ground),camera=photographs(key,valid)
        p=WORK/"Distance"/(key+".json")
        match(key.replace("Car",""),read(p),camera,{})
        file=frame(key,False,WORK,"Distance",POSES)
        if not (file.stat().st_mtime_ns>=p.stat().st_mtime_ns>=(WORK/"packages.json").stat().st_mtime_ns):
            raise ValueError("Old capture "+key)
        valid(file,(1920,1080))
        with Image.open(file) as im:
            low=np.asarray(im,dtype=np.int16)[:,:,:3]
        if key=="grocer":
            if int((np.abs(low-high).max(2)>22).sum())>200:
                raise ValueError("Check unaffected shop")
            continue
        if key.startswith("game"):
            region=at_height(camera,plots[0 if "Car" in key else 1]["gate"])
            results[key]=metrics(high[region],low[region],ground[region])
        else:
            results[key]=metrics(high,low,ground)
        if key.startswith("game") or key in ("steps","walk"):
            print(key,results[key],flush=True)
    sizes={k:sum((folder/n).stat().st_size for n in SPECIAL) for k,folder in (("source",BASE),("reduced",TRIAL))}
    print("Two mesh packages in bytes",sizes,flush=True)
    (WORK/"measure.json").write_text(json.dumps(dict(cameras=results,package_bytes=sizes),indent=1))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--sun",action="store_true")
    if parser.parse_args().sun:
        sunlight()
    else:
        measure()
