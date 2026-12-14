"""Evidence shared between the one-page review and the private lighting test."""
import re
import numpy as np
from day_project import HERE,WORK,COPY,INDEX,CORE,LEVEL,SKY,FIELD,read,street,check as project,digest
from day_measure import measure,cards
from field_check import signature
from front_check import BAD
from home_check import drawn

SETTINGS=HERE/"daylight.json"
LOOKS=read(SETTINGS)
LIGHTS=("cloud","sun")
SCENES=("City","Village")
RANGES={"cloud":(1.1,1.5),"sun":(2.5,4.0)}


def shot(mode,light,pose):
    poses=list(LOOKS[mode]["poses"])
    n=LIGHTS.index(light)*len(poses)+poses.index(pose)+1
    return WORK/mode/f"{mode}_{n:02}_{light}_{pose}.png"


def reference(mode,key):
    if mode=="Village":
        return read(FIELD/"Shop"/(key.replace("game","shop")+".json"))
    return read(street.WORK/"Fronts"/(key+".json"))


def camera(ref,actual,mode,light,key):
    for k in ("eye_sim_m","eye_world_cm","eye_z_m","roll_deg","pitch_deg","yaw_deg","fov_h_deg"):
        np.testing.assert_allclose(ref[k],actual[k],rtol=0,atol=.003)
    ev=float(re.search(r"\bev=([0-9.]+)",LOOKS[mode][light])[1])
    settings=dict(light_preset=LOOKS[light].split()[0],output_size=[1920,1080],screen_percentage=100,
                  dynamic_resolution_mode=0,scalability_level=3,frozen=not key.startswith("game"))
    if any(actual[k]!=v for k,v in settings.items()) or not abs(actual["ev100"]-ev)<.001:
        raise ValueError("Different capture settings "+key)
    if key.startswith("game"):
        h=int(key[4:])
        # Game height is relative to the look target. The ground under the
        # camera itself rises at the back of the 150 m village view.
        datum=.1 if mode=="Village" else 0
        np.testing.assert_allclose([actual["eye_z_m"],actual["fov_h_deg"],actual["pitch_deg"]],
            [h+datum,50,{40:-42.1778,90:-50,150:-52.7817}[h]],atol=.003,rtol=0)
        if mode=="Village":
            np.testing.assert_allclose(actual["height_above_ground_m"],ref["height_above_ground_m"],atol=.003,rtol=0)


def verify_log(text,scene,meter):
    if re.search(BAD,text) or "Battle view done:" not in text or "LogExit: Exiting." not in text:
        raise ValueError("Check "+scene+" game log")
    keys=LOOKS[scene]["poses"]
    if text.count("taken with size: 1920 x 1080")!=(2 if meter else len(keys)*2):
        raise ValueError("Frame count changed")
    applied=re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",text)
    if applied!=([] if meter else ["overcast"])+[LOOKS[k]+" "+LOOKS[scene][k] for k in LIGHTS]:
        raise ValueError("Unexpected light commands")
    if text.count("Cards: cards placed")!=(2 if meter else 0):
        raise ValueError("Check metering cards")
    if scene=="Village":
        buildings={f["id"] for f in read(COPY/CORE[4])["features"] if f["type"]=="building"}
        if ("Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in text or
            "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)" not in text or
            drawn(text,False,buildings)!=13):
            raise ValueError("Unexpected Battle scenario")
    if not meter:
        order=re.findall(r"CameraWrite: [^\r\n]+/([a-zA-Z0-9_]+)\.json ",text)
        if order!=[l+"_"+p for l in LIGHTS for p in keys]:
            raise ValueError("Camera order changed")
        if text.count("CameraGame: ")!=6:
            raise ValueError("Missing live cameras")


def sources():
    project()
    model=read(street.WORK/"Fronts/report.json")
    fact=read(WORK/"street.json")
    if (signature(WORK,"","street")!=digest(WORK/"street.json") or
        fact["meshes"]!=sorted(model["fixed"]+list(model["target"].values())) or
        fact["script"]!=digest(HERE/"day_import.py") or fact["map"]!=digest(COPY/LEVEL) or
        fact["sky"]!=digest(COPY/SKY) or fact["clouds"]!=1 or fact["battleClouds"]!=1):
        raise ValueError("Check street and sky setup")
    for name,sha in model["files"].items():
        if digest(COPY/name)!=sha:
            raise ValueError(name)
    for scene in SCENES:
        for meter in (False,True):
            mode=("Meter" if meter else "")+scene
            required=dict(script=HERE/"daylight.ps1",capture=HERE/"day_capture.ps1",settings=SETTINGS,
                          runtime=COPY/CORE[3],map=COPY/LEVEL)
            if meter:
                required["meter"]=HERE/"day_meter.ps1"
            for key,path in required.items():
                if signature(WORK,mode,key)!=digest(path):
                    raise ValueError("Unexpected input "+str(path))
            verify_log((WORK/mode/(mode+".log")).read_text(errors="replace"),scene,meter)


def check(valid):
    sources()
    for mode in SCENES:
        for light in LIGHTS:
            test=cards(WORK/("Meter"+mode),light)
            low,high=RANGES[light]
            print(mode,light,"open to shade",round(test["ratio"],3))
            if not low<=test["ratio"]<=high:
                raise ValueError("Revisit the balance between sun and sky")
            for key in LOOKS[mode]["poses"]:
                f=shot(mode,light,key)
                data=f.parent/(light+"_"+key+".json")
                if f.stat().st_mtime_ns<data.stat().st_mtime_ns or data.stat().st_mtime_ns<(WORK/"street.json").stat().st_mtime_ns:
                    raise ValueError("Stale "+str(f))
                valid(f,(1920,1080))
                camera(reference(mode,key),read(data),mode,light,key)
    for light in LIGHTS:
        values=measure(shot("City",light,"row"),shot("City",light,"shop"))
        print(light,{k:v.round(1) for k,v in values.items()})
        if np.ptp(values["sky"])<4 or min(values["display"][1],values["upstairs"][1])<48:
            raise ValueError("Check street exposure and sky")
    print("PASS 28 matching views and four pairs of grey cards")


if __name__=="__main__":
    from gallery import valid
    check(valid)
