"""Validate the parked wheel comparison, the cab comparison and the three finishes."""
import json,sys
from PIL import Image
import numpy as np
from rim_project import WORK,FRONT,HERE,BUILD,MODES,LEVEL,read,digest,verify
from fleet_check import counts,difference,same_camera
from nose_check import TITLES as CAB,NEAR,DETAILS,FAR,paints,bonnet_samples,check_paint,read_capture
from rim_runtime import SCENARIO

VIEWS=read(HERE/"rim_views.json")
WHEELS={"Front wheel":"hub","Tread":"tread","Rear wheel":"rearwheel","Both wheels":"side",
        "Quarter":"quarter","Sun":"hubSun","Both in sun":"sideSun",
        "40 m":"game40","90 m":"game90","150 m":"game150"}
TITLES=(CAB[0],"Tyres and rims",*CAB[1:])


def model(mode):
    record=read(WORK/mode/"model.json")
    m=record["model"]
    if mode=="Stock":
        if m!=read(FRONT/"Control/model.json")["model"]:raise ValueError("Original cab")
        return
    original=read(FRONT/"Trim/model.json")["model"]
    if (m["slots"]!=original["slots"] or m["materials"]!=original["materials"] or
        record["state"]!="saved" or record["mode"]!=mode):
        raise ValueError("Check cab slots")
    rows=read(BUILD/"wheels.json")["models"]
    for item,base,level in zip(rows,original["levels"],m["levels"],strict=True):
        count=item["original"]-item["oldWheels"]+item["wheels"]
        if (count!=item["triangles"] or item["original"]!=base["tris"] or item["radius"]!=.525 or
            level!={**base,"tris":base["tris"] if mode=="Control" else count}):
            raise ValueError("Check imported wheels "+mode)


def capture(mode,valid,full):
    verify(mode,full=full)
    model(mode)
    return read_capture(WORK,mode,valid,"rim.ps1","rim_views.json",VIEWS,"Rim",SCENARIO)


def materials(frame):
    # Calibrated on the face-on hub camera. The inner annulus includes the
    # open rim and painted lands. The outer one samples the whole sidewall.
    y,x=np.ogrid[:frame.shape[0],:frame.shape[1]]
    radius=(x-966)**2+(y-550)**2
    steel=frame[(radius>149**2)&(radius<196**2),:3]
    tyre=frame[(radius>284**2)&(radius<369**2),:3]
    return np.round([tyre.mean(),*np.percentile(steel.mean(axis=1),(10,90))],2).tolist()


def contrast(before,after):
    if (not np.isfinite([before,after]).all() or not 15<after[0]<before[0]-10
        or not 3<after[1]<before[1]-10 or after[2]-after[1]<55):
        raise ValueError(("Check sidewall, vent and paint",before,after))


def compare(old,new,same):
    def measure(item,probe):
        with Image.open(item[0]) as im:return probe(np.asarray(im))
    def change(a,b):
        return round(float(difference(a[0],b[0]).mean()),7)
    finish=measure(new["front"],check_paint)
    bands={}
    for key in ("hub","hubSun"):
        bands[key]=[measure(d[key],materials) for d in (old,new)]
        contrast(*bands[key])
    changed={k:change(old[k],new[k]) for k in ("hub","tread","rearwheel","side","hubSun","group","game40","game90","game150")}
    # Strong local response, and much less change at each higher game camera.
    if min(changed[k] for k in ("hub","tread","rearwheel","hubSun"))<.06 or not (
           0<changed["game150"]<changed["game90"]<changed["game40"]<changed["group"]<changed["side"]):
        raise ValueError(("Check wheel coverage",changed))
    levels={}
    for key,d in zip(MODES[:3],(old,new,same),strict=True):
        if not all(same_camera(d["close0"][1],d[k][1]) for k in ("close1","close2","repeat")):
            raise ValueError("Detail camera drift")
        middle,far,repeat=[change(d["close0"],d[k]) for k in ("close1","close2","repeat")]
        levels[key]=[middle,far,repeat]
        if not repeat<.003 or not repeat<middle<far<.4:
            raise ValueError(("Check level switch",levels))
    samples={}
    drift={}
    for key in ("group","groupSun",*FAR.values()):
        a,b,c=counts(difference(new[key][0],same[key][0]),new[key][1],.83)
        if min(a,c)<=10*max(1,b):raise ValueError("Variation lost "+key)
        _,after=paints(same[key],new[key])
        before=measure(old[key],lambda frame:bonnet_samples(frame,old[key][1]))
        drift[key]=int(np.max(np.abs(np.array(after)-before)))
        if drift[key]>3:raise ValueError("Paint changed outside wheel on "+key)
        samples[key]=[a,b,c]
    return dict(front=finish,materials=bands,deltas=changed,levels=levels,variation=samples,bonnetDrift=drift)


def records(valid,full=False):
    old,new,same,previous=[capture(k,valid,full) for k in MODES]
    files={}
    for k in VIEWS:
        frames=[s[k] for s in (old,new,same,previous)]
        if not all(same_camera(frames[0][1],meta) for _,meta in frames[1:]):
            raise ValueError("Camera mismatch "+k)
        files[k]=[digest(p) for p,_ in frames]
    # The only change between the two revised scenes is the parked actor setup.
    base=read(WORK/"Control/copy.json")
    from rim_project import CAB as MESH
    from nose_identical import SURFACE
    for mode in MODES:
        source_files=read(WORK/mode/"copy.json")
        if digest(WORK/mode/"runtime.json")!=digest(WORK/"Control/runtime.json"):
            raise ValueError("Different build or inputs")
        allowed={"Stock":{MESH,SURFACE},"Identical":{LEVEL}}.get(mode,set())
        changed={k for k in set(source_files)|set(base)
                 if source_files.get(k,[None])[0]!=base.get(k,[None])[0]}
        if changed!=allowed:raise ValueError(("Check source files",mode,changed))
    metrics=compare(old,new,same)
    print(metrics)
    record=dict(images=files,**metrics)
    saved=WORK/"review.json"
    if full:saved.write_text(json.dumps(record,indent=1))
    elif record!=read(saved):raise ValueError("Inspect the wheel captures first")
    return old,new,same,previous


def cards(valid,image):
    return assemble(image,*records(valid))


def assemble(image,old,new,same,previous):
    def pair(i,views,other,note):
        def pack(d):return {name:image(d[key][0]) for name,key in views.items()}
        zoom={label:{"game40":3,"game90":5,"game150":8}[k.removesuffix("Sun")]
              for label,k in views.items() if k.startswith("game")}
        return dict(name=TITLES[i],**({"enlarge":zoom} if zoom else {}),source="Private Battle · parked ADC models",note=note,
                    views=pack(new),installed=pack(other),primary="Varied" if other is same else "Revised",
                    baseline="Identical" if other is same else "Original")
    return [pair(0,NEAR,same,"Same vehicle, three finishes. Compare the roof loads, bonnets and road dirt. The middle cab stays the same."),
            pair(1,WHEELS,old,"Compare the tread, the openings in the steel rim and the wear on its lip. The same cab is parked in both views."),
            pair(2,DETAILS,previous,"Same paint and roof load. Compare the grille, lamps, bumper, mirrors, arches and wheels."),
            pair(3,FAR,same,"Look outside the village shop. Compare the same three vehicles with different finishes and roof loads.")]


def install(doc,items):
    units=doc["review"]["units"]
    names=[r["name"] for r in units]
    group=[r for r in names if r in TITLES]
    i=names.index("Light transport")
    if ([r["name"] for r in items]!=list(TITLES) or group not in (list(CAB),list(TITLES))
        or names[i-len(group):i]!=group):
        raise ValueError("Transport grouping")
    units[i-len(group):i]=items


def publish():
    from gallery import SITE,refresh_review,valid
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image)))


if __name__=="__main__":
    if sys.argv[1:]==["--publish"]:publish()
    elif len(sys.argv)==1:
        from gallery import valid
        records(valid,True)
    else:raise SystemExit("Audit then --publish")
