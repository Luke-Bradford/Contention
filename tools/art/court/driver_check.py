"""Match private Battle captures of the same painted transport with and without a driver."""
import json,re,sys
import numpy as np
from PIL import Image
from field_check import signature
from front_check import BAD
from drive_check import capture,camera,pairs,LIGHT,SUN
from driver_project import WORK,DRIVE,MODES,CREW,HERE,PLAN,read,digest,inspect
import drive_motion as movie

SCRIPT="driver.ps1"
VIEWS=read(HERE/"driver_views.json")


def inputs(full):
    baseline=None
    for mode in MODES:
        expected=read(DRIVE/"Current/model.json")["drawn"]
        inspect(mode,full=full)
        folder=WORK/mode
        ids={k:v[0] for k,v in read(folder/"copy.json").items()}
        if baseline and baseline!=ids:raise ValueError("Different sources")
        baseline=ids
        if mode in CREW:
            log=(folder/"Import.log").read_text(encoding="utf-8-sig")
            if "Verified seated driver" not in log or re.search(BAD,log):raise ValueError("Check import")
            for level,row in zip(expected["lods"],read(PLAN)["models"][CREW[mode]],strict=True):
                if level["tris"]!=row["original"] or row["original"]-row["removed"]+row["added"]!=row["triangles"]:
                    raise ValueError(row)
                level["tris"]=row["triangles"]
        if read(folder/"model.json")["drawn"]!=expected:raise ValueError("Cab readback "+mode)


def frames(mode,valid):
    static=WORK/"Stills"
    root=static/mode
    text=capture(static,mode,SCRIPT,["overcast",LIGHT,SUN],work=WORK)
    if (signature(static,mode,"views")!=digest(HERE/"driver_views.json")
        or text.count("taken with size: 1920 x 1080")!=len(VIEWS)
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",text)!=list(VIEWS)
        or "Orders: move squads" in text):
        raise ValueError("Check stills "+mode)
    shots={}
    for i,key in enumerate(VIEWS,1):
        path=root/f"{mode}_{i:02}_{key}.png"
        meta=root/(key+".json")
        if not (WORK/mode/"model.json").stat().st_mtime_ns<meta.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError("Stale "+key)
        valid(path,(1920,1080))
        data=read(meta)
        label="sun" if key.endswith("Sun") else key
        camera(label,data,{label:VIEWS[key]})
        shots[key]=(path,data)
    return shots


def rgb(path):
    with Image.open(path) as img:return np.asarray(img.convert("RGB"),dtype=np.int16)


def delta(a,b):
    return np.abs(rgb(a[0])-rgb(b[0])).max(axis=2)


def region(diff):
    yy,xx=np.where(diff>8)
    if not len(yy):return []
    return [int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())]


def evaluate(old,new,labels):
    report={}
    window={}
    for key in VIEWS:
        pairs(old[key][1],new[key][1])
        diff=delta(old[key],new[key])
        report[key]=[int((diff>8).sum()),int((diff>22).sum()),region(diff)]
        if key.startswith("game"):
            outside=report[key][1]-int((diff[380:650,825:1140]>22).sum())
            if outside>64:raise ValueError(("Landscape changed",key,outside))
        if key in ("profile","profileSun","close0","close1","close2","face","faceSun"):
            area=diff[280:708,128:592] if key.startswith("face") else diff[200:768,260:947]
            window[key]=int((area>8).sum())
    detail={}
    for mode,table in zip(labels,(old,new),strict=True):
        result=[]
        for key in ("close1","close2","repeat"):
            pairs(table["close0"][1],table[key][1])
            value=delta(table["close0"],table[key])
            result.append(int((value>8).sum()))
        detail[mode]=result
    print(labels,"Cab",window,"Detail",detail,"At height",
          [report["game"+h][:2] for h in ("40","90","150")],flush=True)
    validate(window,detail)
    return dict(pixels=report,window=window,detail=detail)


def validate(window,detail):
    for key,minimum in [("face",1500),("faceSun",500),("profile",12000),("profileSun",2500),
                        ("close0",10000),("close1",10000),("close2",10000)]:
        if window[key]<minimum:raise ValueError(("Inspect occupant",key,window[key]))
    for mid,far,repeat in detail.values():
        if not repeat<3500<mid<far:raise ValueError(("Check detail levels",mid,far,repeat))


def review(valid,full=False):
    inputs(full)
    tables={mode:frames(mode,valid) for mode in MODES}
    data={k:evaluate(tables["Empty"],tables[k],["Empty",k]) for k in CREW}
    data["pair"]=evaluate(tables["Current"],tables["Other"],list(CREW))
    data["images"]={key:[digest(table[key][0]) for table in tables.values()] for key in VIEWS}
    data["bodies"]={k:digest(WORK/k/"model.json") for k in MODES}
    saved=WORK/"stills.json"
    if full:saved.write_text(json.dumps(data,indent=1))
    elif read(saved)!=data:raise ValueError("Review new cab")
    return tables


def footage():
    inspect("Current")
    result=dict(cab=digest(WORK/"Current/model.json"),config=digest(movie.CONFIG),
                processor=digest(HERE/"drive_motion.py"),takes={})
    for view in movie.LABELS:
        take=movie.check(view,WORK,SCRIPT)
        print(view,take["changed"],take["repeatPixels"],flush=True)
        result["takes"][view]=dict(source=take,movie=movie.encode(view,WORK))
    (WORK/"motion.json").write_text(json.dumps(result,indent=1))


if __name__=="__main__":
    from gallery import valid
    if len(sys.argv)==1:review(valid,True)
    elif sys.argv[1:]==["--motion"]:footage()
    else:raise SystemExit("No arguments for stills or --motion")
