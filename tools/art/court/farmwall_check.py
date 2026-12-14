"""Survey the private gate and wall screens, their neighbouring materials and a return visit."""
import re
import numpy as np
from farmwall_project import (HERE,WORK,BASE,TRIAL,SLOTS,BARN,BUILD,read,digest,independent,verify)
from apron_check import signature,check_run,GABLE,HIP,frame,match,AERIAL,pixels

RECIPE=HERE/"farmwall_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
LABELS={"South wall":"south","Across a joint":"joint","Corner":"corner","By the barn":"yard",
        "East wall":"east","Gate":"gate","West wall":"west","North wall":"north",
        "40 m":"game40","Gate at 40 m":"game40Gate","90 m":"game90","150 m":"game150",
        "Low sun":"southSun","Sun at corner":"cornerSun","Sun over yard":"courtSun","40 m in sun":"game40Sun"}


def packages():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json") or
            reg["packages"]!=digest(WORK/"packages.json") or
            set(data["parents"])!={"/Game/"+k[8:-7] for k in SLOTS}):
        raise ValueError("Reopen farm wall materials")
    files={}
    for k,v in reg["files"].items():
        p=independent(TRIAL/k,TRIAL)
        if digest(p)!=v or (data["files"][k] if k in data["files"] else digest(BASE/k))!=v:
            raise ValueError("Package drift "+k)
        files[k]=p
    retired=set(data.get("superseded",[]))
    if (set(data["files"])-set(files)!=retired or any(
            not re.fullmatch(r"Content/Bench/Field/Farmwall/M_Farm(?:Concrete|Fieldstone)_[a-f0-9]{14}\.uasset",k)
            for k in retired)):
        raise ValueError("Unreferenced wall assets")
    return files


def camera(k,a,b):
    key=k.removesuffix("Gate")
    match(key,a,b,{})
    spec=VIEWS[k]
    if len(spec)==3:
        h=int(re.search(r"\d+",key).group())
        dx,dy=AERIAL[h]
        # The gate look target is on a raised track. Pin its measured world
        # height and verify both cameras apart from the flat yard target.
        datum=.340477 if k=="game40Gate" else .1
        spec=(spec[0]+dx,spec[1]+dy,h+datum,a["pitch_deg"],spec[2],50)
    actual=[*a["eye_sim_m"],a["eye_z_m"],a["pitch_deg"],a["yaw_deg"],a["fov_h_deg"]]
    np.testing.assert_allclose(actual,spec,atol=.003,rtol=0)


def repetition(cam,im):
    """Project corresponding patches exactly one wall cell apart on the near face."""
    from linden_density import project
    groups=[]
    for offset in (0.,2.):
        xy=np.array([project(cam,(x+offset,351.3,z)) for z in np.linspace(.32,1.11,19)
                     for x in np.linspace(215.7,218.85,89)])
        u,v=np.floor(xy).astype(int).T
        if u.min()<0 or v.min()<0 or u.max()>=1920 or v.max()>=1080:
            raise ValueError("Recheck face projection")
        groups.append(im[v,u].mean(axis=1))
    return float(np.corrcoef(groups)[0,1])


def check(valid):
    verify(full=True)
    packages()
    for name,project in (("Control",BASE),("Wall",TRIAL)):
        check_run(name,project,WORK,HERE/"farmwall.ps1",mesh=GABLE,poses=POSES,additional=(HIP,))
        logs=(WORK/name/(name+".log")).read_text(encoding="utf-8-sig")
        if (signature(WORK,name,"views")!=digest(RECIPE)
             or signature(WORK,name,"barn")!=digest(BASE/BARN)
             or "Battle tick 1200 hash 74c59d1b4c411375" not in logs
             or "Map view: walls on 367 cells, 16 piers" not in logs):
            raise ValueError("Survey or simulation drift")
        for k in SLOTS:
            if signature(WORK,name,k.split("MI_")[-1][:-7])!=digest(project/k):
                raise ValueError(k)
    frames={}
    for k in POSES:
        a,b=(frame(k,control,WORK,"Wall",POSES) for control in (False,True))
        meta=[p.parent/(k+".json") for p in (a,b)]
        camera(k,*map(read,meta))
        for p,m in zip((a,b),meta):
            valid(p,(1920,1080))
            if p.stat().st_mtime_ns<m.stat().st_mtime_ns:
                raise ValueError("Stale "+k)
        if meta[0].stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns:
            raise ValueError("Old save")
        left,right=pixels(a),pixels(b)
        diff=np.max(abs(left-right),axis=2)
        changed=int((diff>22).sum())
        print(k,changed)
        if k in ("south","southSun"):
            old,new=[repetition(read(meta[0]),im) for im in (right,left)]
            print("Neighbouring cells",old,new)
            if not (old>.5 and abs(new)<old*.65):
                raise ValueError("Inspect repeating wall")
        if k in ("shop","elsewhere"):
            if changed>2400 or diff.mean()>4:
                raise ValueError(("Check distant wall",k,changed))
        elif k=="gate":
            # The track dominates the frame. Inspect the visible wall left
            # of the gatepost and separately guard the open carriageway.
            if (diff[420:531,50:228]>22).sum()<9700 or (diff[466:588,872:1108]>22).sum()>800:
                raise ValueError("Check gate and approach")
        elif k=="returning":
            repeat=np.max(abs(left-pixels(frames["south"][0])),axis=2)
            if repeat.mean()>6:
                raise ValueError("Different on return")
        elif changed<(390 if k.startswith("game") else 24000):
            raise ValueError("Check wall in "+k)
        frames[k]=(a,b)
    return frames


def card(valid,image):
    paths=check(valid)
    return dict(name="Farm wall",source="Unreal · private Battle map",primary="Fieldstone",baseline="Original",
        note="Follow the courses past the barn to the gate. The stones, darker footing and weathered lime cap change along the wall. The gate and the original wall geometry stay in place.",
        views={label:image(paths[k][0]) for label,k in LABELS.items()},
        installed={label:image(paths[k][1]) for label,k in LABELS.items()})
