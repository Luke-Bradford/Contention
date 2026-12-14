"""Check the starting transport in the two private Battle runs."""
from math import cos, sin, tan, radians
import json, re, sys
from pathlib import Path
from PIL import Image
import numpy as np
from field_check import signature
from front_check import BAD
from drive_project import (WORK, MODES, MOTOR, RIM, PAINT, HERE, ASSET, BUILD, SCENARIO,
                           body, verify, read, digest)

VIEWS=read(HERE/"drive_views.json")
STATIC=WORK/"Stills"
CAMERAS={"40":-42.1778,"90":-50.,"150":-52.78174}
LIGHT="overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45"
SUN="lowsun pitch=-26 yaw=52 sky=2.6 angle=1.5 ev=12.21"


def camera(key,meta,views=VIEWS,ground=.36468):
    sun=key=="sun"
    game=key.startswith("game")
    required=dict(output_size=[1920,1080],screen_percentage=100,scalability_level=2,
                  dynamic_resolution_mode=0,fov_axis="horizontal",frozen=not game,
                  light_preset="lowsun" if sun else "overcast")
    if any(meta[k]!=v for k,v in required.items()) or abs(meta["ev100"]-(12.21 if sun else 11.45))>.001:
        raise ValueError("Render settings "+key)
    target=list(map(float,views[key].split()))
    x,y=meta["eye_sim_m"]
    z=meta["eye_z_m"]
    yaw,pitch,fov=[meta[k] for k in ("yaw_deg","pitch_deg","fov_h_deg")]
    np.testing.assert_allclose(meta["eye_world_cm"],[100*x,-100*y,100*z],rtol=0,atol=.004)
    if game:
        h=key[4:]
        length=int(h)/tan(radians(-pitch))
        target.extend([float(h),CAMERAS[h],50.])
        actual=[x+length*cos(radians(yaw)),y-length*sin(radians(yaw)),yaw,z-ground,pitch,fov]
    else:
        actual=[x,y,z,pitch,yaw,fov]
        if abs(abs(yaw)-180)<.0001:actual[4]=abs(yaw)
    np.testing.assert_allclose([*actual,meta["roll_deg"]],[*target,0],rtol=0,atol=.002)


def pairs(a,b):
    for key in ("eye_world_cm","eye_sim_m","eye_z_m","pitch_deg","yaw_deg","roll_deg",
                "fov_h_deg","height_above_ground_m","ev100"):
        np.testing.assert_allclose(a[key],b[key],rtol=0,atol=.002)


def inputs(mode,full):
    verify(mode,full=full)
    original=read(MOTOR/"body.json")
    doc=read(body(mode))
    target=original["original"]
    if mode=="Current":
        m=read(RIM/"Tyre/model.json")["model"]
        target=dict(slots=m["slots"],anchors=target["anchors"],mats=[PAINT,*m["materials"][1:]],
                    lods=[dict(tris=r["triangles"],uv=5,sections=3,mapping=[0,1,2])
                          for r in read(BUILD/"wheels.json")["models"]])
    if doc["drawn"]!=target:raise ValueError("Body readback "+mode)
    log=(WORK/mode/"Import.log").read_text(encoding="utf-8-sig")
    if "Verified Drive model "+mode not in log or re.search(BAD,log):
        raise ValueError("Check body import "+mode)
    return doc["after"]


def capture(root,mode,script,lights,fps=30,work=WORK):
    report=work/mode/"model.json"
    d=root/mode
    trial=work/mode/"Trial"
    for label,path in (("report",report),("script",HERE/script),
                       ("runtime",trial/"Binaries/Win64/UnrealEditor-Contention.dll")):
        if signature(root,mode,label)!=digest(path):
            raise ValueError("Check input "+label)
    text=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,text) or SCENARIO not in text or "Battle view done:" not in text
        or "LogExit: Exiting." not in text or "Battle view: vehicle adc_ltv drawn with its hull" not in text
        or "usage: Contention." in text or "-UseFixedTimeStep" not in text or f"-FPS={fps}" not in text
        or re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",text)!=lights):
        raise ValueError("Check Battle log "+str(d))
    return text


def stills(mode,valid,work=WORK,script="drive.ps1"):
    static=work/"Stills"
    root=static/mode
    text=capture(static,mode,script,["overcast",LIGHT,SUN],work=work)
    if (signature(static,mode,"views")!=digest(HERE/"drive_views.json")
        or text.count("taken with size: 1920 x 1080")!=len(VIEWS)
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",text)!=list(VIEWS)
        or "Orders: move squads" in text):
        raise ValueError("Check stills "+mode)
    shots={}
    for i,key in enumerate(VIEWS,1):
        path=root/f"{mode}_{i:02}_{key}.png"
        meta=root/(key+".json")
        if not (work/mode/"model.json").stat().st_mtime_ns<meta.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError("Stale "+key)
        valid(path,(1920,1080))
        data=read(meta)
        camera(key,data)
        shots[key]=(path,data)
    return shots


def changes(old,new):
    def rgb(path):
        with Image.open(path) as image:return np.asarray(image.convert("RGB"),dtype=np.int16)
    values={}
    for k in VIEWS:
        pairs(old[k][1],new[k][1])
        diff=np.max(abs(rgb(old[k][0])-rgb(new[k][0])),axis=2)>22
        total=int(diff.sum())
        values[k]=[total]
        if k.startswith("game"):
            inside=int(diff[380:650,825:1140].sum())
            values[k].append(total-inside)
            if inside<300 or total-inside>max(64,inside//10):
                raise ValueError(("Compare the starting field",k,values[k]))
        elif k in ("quarter","doors","tyre","cabin","windscreen") and total<12000:
            raise ValueError("Check model on "+k)
    return values


def records(valid,full):
    lists=[read(WORK/k/"copy.json") for k in MODES]
    if {k:v[0] for k,v in lists[0].items()}!={k:v[0] for k,v in lists[1].items()}:
        raise ValueError("Mismatched source files")
    info={k:inputs(k,full) for k in MODES}
    old,new=[stills(mode,valid) for mode in MODES]
    delta=changes(old,new)
    print("Changed pixels, then those outside vehicle region at height",delta)
    record=dict(bodies=info,pixels=delta,images={k:[digest(p[k][0]) for p in (old,new)] for k in VIEWS})
    file=STATIC/"review.json"
    if full:file.write_text(json.dumps(record,indent=1))
    elif record!=read(file):raise ValueError("Review new images before publishing")
    return old,new


if __name__=="__main__":
    from gallery import valid
    records(valid,True)
