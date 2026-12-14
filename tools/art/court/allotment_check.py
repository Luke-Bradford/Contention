"""Match the original yard views against the privately planted Battle level."""
import json
import re
import numpy as np
from PIL import Image
from allotment_project import BASE,TRIAL,WORK,BUILD,HERE,LEVEL,NAMES,verify,read,digest
from allotment_survey import survey,check_terrain
from frontage_project import GABLE,HIP
from rose_battle import match,frame,check_run,signature
from linden_density import project

RECIPE=HERE/"allotment_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
AERIAL={40:(-35.71668,25.94969),90:(-61.09613,44.38892),150:(-92.17258,66.96729)}


def camera(name,a,b):
    spec=VIEWS[name]
    match(name.replace("shop","game"),a,b,{})
    for c in (a,b):
        actual=[*c["eye_sim_m"],c["eye_z_m"]]
        if len(spec)==3:
            h=int(re.search(r"\d+",name).group(0))
            u,v=AERIAL[h]
            target=[spec[0]+u,spec[1]+v,h+.1,spec[2]]
            actual.append(c["yaw_deg"])
        else:
            actual.extend(c[k] for k in ("pitch_deg","yaw_deg","fov_h_deg"))
            target=spec
        np.testing.assert_allclose(actual,target,atol=.003,rtol=0)


def region(cam,polygon):
    points=[project(cam,(x,y,z)) for x,y in polygon for z in (.10,.95)]
    low=np.clip(np.floor(np.min(points,axis=0)),0,cam["output_size"]).astype(int)
    high=np.clip(np.ceil(np.max(points,axis=0)),0,cam["output_size"]).astype(int)
    if np.any(high<=low):
        raise ValueError("Plot outside view")
    return np.s_[low[1]:high[1],low[0]:high[0]]


def pictures():
    return {k:tuple(frame(k,original,WORK,"Allotment",POSES) for original in (False,True)) for k in POSES}


def pixels(p):
    with Image.open(p) as img:
        return np.asarray(img,dtype=np.int16)[:,:,:3]


def measure(paths,plots):
    for k,(a,b) in paths.items():
        cam=read(a.parent/(k+".json"))
        delta=np.max(abs(pixels(a)-pixels(b)),axis=2)
        counts={"full":int((delta>22).sum())}
        if len(VIEWS[k])==3:
            indices=[0] if "game40" in k else [1] if "shop40" in k else [0,1]
            for i in indices:
                for kind in ("bed","yard"):
                    box=region(cam,plots[i][kind])
                    counts[plots[i]["plot"]+kind]=int((delta[box]>22).sum())
        if k=="repeat":
            counts["again"]=max(float(np.max(abs(pixels(p)-pixels(q)),axis=2).mean())
                                for p,q in zip((a,b),paths["cabbage"]))
        yield k,counts


def validate_counts(k,c):
    if k=="door":
        if c["full"]>2200:
            raise ValueError("Check the unchanged shop front")
    elif len(VIEWS[k])==3:
        cutoff=1100 if "150" in k else 2500 if "90" in k else 7500
        if any(value<cutoff for value in c.values()):
            raise ValueError(("Check the two rear plots",k,c))
    elif c["full"]<22000:
        raise ValueError("No clear change in "+k)
    if k=="repeat" and c["again"]>6:
        raise ValueError("Unstable return to shop bed")


def check(valid):
    verify(full=True)
    if signature(WORK,"","packages")!=digest(WORK/"packages.json"):
        raise ValueError("Changed imported packages")
    for label,project_dir in (("Control",BASE),("Allotment",TRIAL)):
        check_run(label,project_dir,WORK,HERE/"allotment.ps1",mesh=GABLE,additional=(HIP,),poses=POSES)
        if signature(WORK,label,"views")!=digest(RECIPE):
            raise ValueError("Stale cameras")
        check_terrain(WORK/label)
    plots=survey()
    packages=read(WORK/"packages.json")
    for plot,name in zip(plots,NAMES,strict=True):
        rec=read(BUILD/(name+".json"))
        entry=packages["gardens"][name]
        if (rec["plot"]!=json.loads(json.dumps(plot)) or entry["pivot"]!=[*plot["gate"],.1]
            or entry["address"]!=plot["address"] or entry["hulls"]!=0
            or entry["mesh"]["triangles"]!=rec["triangles"] or sum(rec["parts"].values())!=rec["triangles"]):
            raise ValueError("Plot changed "+name)
    paths=pictures()
    for k,pair in paths.items():
        camera(k,*[read(p.parent/(k+".json")) for p in pair])
        for p in pair:
            meta=p.parent/(k+".json")
            if p.stat().st_mtime_ns<meta.stat().st_mtime_ns:
                raise ValueError("Stale image "+k)
            valid(p,(1920,1080))
        if pair[0].stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns:
            raise ValueError("Capture predates import")
    for k,counts in measure(paths,plots):
        print(k,counts)
        validate_counts(k,counts)
    return paths


def cards(valid,image):
    pairs=check(valid)
    lighter=(WORK/"Distance/Distance/script.sha256").is_file()
    if lighter:
        from allotment_far_check import check as distance
        pairs.update(distance(valid,pairs))
    def pair(name,note,poses):
        return dict(name=name,note=note,source="Unreal · private Battle map",
                    primary="Worked plots",baseline="Original",
                    views={label:image(pairs[key][0]) for label,key in poses.items()},
                    installed={label:image(pairs[key][1]) for label,key in poses.items()})
    return [
        pair("Back gardens",
             "Look behind the pink house and the shop. Compare the dug beds, winter greens and tracks in the gravel with the same plots in Battle. "+
             ("These wide views use lighter garden models. The two close views use the detailed models." if lighter
              else "The buildings, tree positions and fences stay fixed."),
             {"90 m":"game90","House · 40 m":"game40","Shop · 40 m":"shop40","150 m":"game150",
              "90 m in sun":"game90Sun","House in sun":"game40Sun","Shop in sun":"shop40Sun"}),
        pair("Behind the house",
             "A worn route crosses the gravel by the shed. The turned earth follows the slope around the fruit tree. Look along the furrows in both skies.",
             {"Garden":"field","Furrows":"ridge","Across the yard":"crossing","Shed":"shed",
              "Garden in sun":"fieldSun","Furrows in sun":"ridgeSun"}),
        pair("Behind the shop",
             "The winter cabbage bed has standing heads, cut stalks and an aisle. The rows stop at the woodpile and fruit tree. The trailer and woodpile are still the existing models.",
             {"Garden":"store","Leaves":"cabbage","Gravel":"trailer",
              "Garden in sun":"storeSun","Leaves in sun":"cabbageSun"})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
