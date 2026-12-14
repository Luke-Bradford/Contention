"""Check the two real Battle sweeps before using either as evidence of the new house."""
import re
from math import atan2,degrees,hypot
import numpy as np
from PIL import Image
from rose_check import geometry
from rose_fit import handoff,BUILD,NAME
from rose_project import HERE,WORK,TRIAL,CONTROL,MESH,digest,read,verify
from field_snapshot import CORE
from field_check import signature
from front_check import BAD

POSES=("game40","game90","game150","lane","front","porch","sills","wing","roof","grocer",
       "frontSun","sillsSun","game40Sun")


def frame(name,control=False,base=WORK,house="Rose",poses=POSES):
    run="Control" if control else house
    return base/run/f"{run}_{poses.index(name)+1:02}_{name}.png"


def sightline(key,c,targets=None):
    # Map north is negative Unreal Y. A matched pair can still point away
    # from the subject, including a pair of identical empty skies.
    if targets is None:
        targets={"wing":(541.,472.7,3.8),"roof":(534.,472.,6.6),
                 "front":(534.,473.,4.0),"frontSun":(534.,473.,4.0)}
    target=targets.get(key)
    if not target:
        return
    x,y=c["eye_sim_m"]
    dx,dy=target[0]-x,y-target[1]
    pitch=degrees(atan2(target[2]-c["eye_z_m"],hypot(dx,dy)))
    yaw=degrees(atan2(dy,dx))
    if abs(pitch-c["pitch_deg"])>4 or abs((yaw-c["yaw_deg"]+180)%360-180)>5:
        raise ValueError("Camera misses the building in "+key)


def match(key,a,b,targets=None):
    for c in (a,b):
        sightline(key,c,targets)
        if (c["output_size"]!=[1920,1080] or c["screen_percentage"]!=100 or c["scalability_level"]!=2
            or c["dynamic_resolution_mode"]!=0 or c["frozen"]==key.startswith("game")
            or c["light_preset"]!=("lowsun" if key.endswith("Sun") else "overcast")
            or abs(c["ev100"]-(12.2 if key.endswith("Sun") else 11.86))>.01):
            raise ValueError("Wrong rendering settings for "+key)
        if key.startswith("game"):
            h=int(key.removeprefix("game").removesuffix("Sun"))
            np.testing.assert_allclose([c["pitch_deg"],c["yaw_deg"],c["fov_h_deg"]],
                                       [{40:-42.1778,90:-50,150:-52.7817}[h],36,50],atol=.01,rtol=0)
        elif key=="lane":
            np.testing.assert_allclose([*c["eye_sim_m"],c["eye_z_m"],c["pitch_deg"],c["yaw_deg"],c["fov_h_deg"]],
                                       [503.45,490.2,1.66,-5.2,30,68],atol=.001,rtol=0)
    for x in ("eye_sim_m","eye_world_cm","eye_z_m","pitch_deg","yaw_deg","roll_deg","fov_h_deg","ev100"):
        np.testing.assert_allclose(a[x],b[x],atol=.003,rtol=0)


def check_run(key,project,base,recipe,*,mesh=MESH,poses=POSES,additional=()):
    root=base/key
    logs=(root/(key+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    rig=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    houses=[p.rsplit("/",1)[1].removeprefix("SM_").removesuffix(".uasset") for p in (mesh,*additional)]
    if (read(root/"files.json")!={p:digest(project/p) for p in (*CORE[1:],mesh,*additional)}
        or signature(base,key,"script")!=digest(recipe)
        or re.search(BAD,logs) or "Battle view done:" not in logs or "LogExit: Exiting." not in logs
        or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs
        or any(f"Map view: building {house} (house_rendered, 2 floors, state 0): run-20 model" not in logs
               for house in houses)
        or "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey), 197 fence panels" not in logs
        or logs.count("taken with size: 1920 x 1080")!=len(poses)
        or re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=rig
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(poses)):
        raise ValueError("Check "+", ".join(houses)+" camera run "+key)


def check(valid):
    geometry()
    verify(full=True)
    _,walls=handoff(read(BUILD/(NAME+".json")))
    np.testing.assert_allclose(read(WORK/"packages.json")["walls_cm"],walls,atol=.01,rtol=0)
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json") or
        digest(CONTROL/MESH)==digest(TRIAL/MESH)):
        raise ValueError("Verify the imported house and the original")
    for label,project in (("Control",CONTROL),("Rose",TRIAL)):
        check_run(label,project,WORK,HERE/"rose.ps1")
    return pairs(valid,WORK,"Rose",POSES,"grocer")


def pairs(valid,base,house,poses,witness,*,targets=None):
    frames={}
    for key in poses:
        meta=[base/q/(key+".json") for q in ("Control",house)]
        match(key,*map(read,meta),targets=targets)
        photos=[]
        frames[key]=tuple(frame(key,c,base,house,poses) for c in (False,True))
        for i,path in enumerate(reversed(frames[key])):
            if (path.stat().st_mtime_ns<meta[i].stat().st_mtime_ns or
                (i and meta[i].stat().st_mtime_ns<(base/"packages.json").stat().st_mtime_ns)):
                raise ValueError("Stale "+str(path))
            valid(path,(1920,1080))
            with Image.open(path) as im:
                photos.append(np.asarray(im,dtype=np.int16)[:,:,:3])
        changed=(np.max(np.abs(photos[0]-photos[1]),axis=2)>22).sum()
        print(key,int(changed))
        if (key==witness and changed>200) or (key!=witness and changed<5000):
            raise ValueError("Inspect the control and house for "+key)
    print("PASS",len(frames),"paired Battle views including",witness,"control")
    return frames


if __name__=="__main__":
    from gallery import valid
    check(valid)
