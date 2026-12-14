"""Confirm which buildings Battle drew, with baseline views at the same coordinates."""
from pathlib import Path
import json
import re
import numpy as np
from PIL import Image
from home_plan import Plan,KEYS
from field_snapshot import ROOT,FIELD,digest,CORE,verify
from field_check import read,signature

POSES=("cottage40","cottage90","cottage150","cottage","porch","garden","orchard",
       "barn40","barn90","barn150","barn","gate","hay","paddock","plots","cottageSun","barnSun")
GAME={f"{label}{height}":(yaw,height) for label,yaw in (("barn",36),("cottage",143),("wood",153)) for height in (40,90,150)}


def folder(root,control):
    return root/"Homes"/"Control" if control else root/"Homes"


def shot(root,pose,control=False):
    prefix="Control" if control else "Homes"
    return folder(root,control)/f"{prefix}_{POSES.index(pose)+1:02}_{pose}.png"


def check_camera(a,b,pose):
    for key in ("eye_sim_m","eye_world_cm","eye_z_m","pitch_deg","yaw_deg","roll_deg",
                "fov_h_deg","height_above_ground_m","output_size","ev100","screen_percentage"):
        if not np.allclose(a[key],b[key],atol=.003 if key=="eye_world_cm" else .0001,rtol=0):
            raise ValueError(f"Camera mismatch at {pose} in {key}")
    sun=pose.endswith("Sun")
    settings=dict(light_preset="lowsun" if sun else "overcast",scalability_level=2,screen_percentage=100,
                  dynamic_resolution_mode=0,output_size=[1920,1080],frozen=pose not in GAME)
    for cam in (a,b):
        if abs(cam["ev100"]-(12.45 if sun else 11.45))>.001 or any(cam[k]!=v for k,v in settings.items()):
            raise ValueError("Look settings changed "+pose)
        if pose in GAME:
            yaw,h=GAME[pose]
            expected=[50,yaw,{40:-42.1778,90:-50,150:-52.7817}[h],h+{143:.31838,36:.1,153:.45901}[yaw]]
            actual=[cam[k] for k in ("fov_h_deg","yaw_deg","pitch_deg","eye_z_m")]
            np.testing.assert_allclose(actual,expected,atol=.003,rtol=0)


def drawn(text,control,expected):
    records=re.findall(r"Map view: building (\w+) \([^\r\n]+?state 0\): ([^\r\n]+)",text)
    if len(records)!=len(expected) or {key for key,_ in records}!=expected:
        raise ValueError("Building draw set changed")
    generated={key for key,label in records if label!="run-20 model"}
    if generated!=(set(KEYS) if control else set()):
        raise ValueError("Unexpected procedural buildings "+str(generated))
    for key,label in records:
        if key in generated and "4 entrances" not in label:
            raise ValueError("Recheck openings for "+key)
    return len(records)-len(generated)


def check(root=FIELD,valid=None):
    verify()
    work=root/"Homes"
    build=root/"Build"
    sources=read(work/"sources.json")
    if not {"home_plan.py","home_mesh.py","import_homes.py","home_roofs.py","home_walls.py",
            "home_weather.py","homes.json","small_weather.json"}<={Path(p).name for p in sources}:
        raise ValueError("Incomplete import")
    for p,sha in sources.items():
        if digest(Path(p))!=sha:
            raise ValueError("Changed import source "+p)
    log=(work/"Import.log").read_text(errors="replace")
    if "Imported Brodek homes" not in log or re.search(r": Error:|degenerate tangent|nearly zero bi-normals|LogMaterial: Warning",log):
        raise ValueError("Import problems")
    raw=read(build/"homes.json")
    weather=read(build/"small_weather.json")
    ue=read(work/"bindings.json")
    if set(raw)!=set(ue) or set(raw)!={"SM_"+k for k in KEYS}:
        raise ValueError("Unexpected mesh set")
    packages=signature(root,"Homes","packages").splitlines()
    if packages!=signature(root,"Homes","capture").splitlines() or len(packages)!=2:
        raise ValueError("Different captured packages")
    for k,sha in zip(KEYS,packages):
        name="SM_"+k
        path=Path("Content/Environment/Buildings/Meshes")/(name+".uasset")
        if (ROOT/path).exists() or digest(root/"Trial"/path)!=sha:
            raise ValueError("Check source vs private import "+name)
        r=raw[name]
        spec=read(build/(name+".json"))
        for label,ext in (("record",".json"),("source",".blend"),("fbx",".fbx")):
            if digest(build/(name+ext))!=r[label]:
                raise ValueError("Stale readback "+name+ext)
        for f,expected in weather[k]["masks"].items():
            if digest(build/f)!=expected:
                raise ValueError("Weather changed "+f)
        plan=json.loads(json.dumps(Plan(k).describe()))
        a=ue[name]
        if (plan!=spec["plan"] or plan!=weather[k]["plan"] or spec["centroid_map_m"]!=plan["centre"]
            or spec["polygon_map_m"]!=plan["polygon"] or r["readback"]!=[{},{}] or r["ids"]!=spec["openings"]
            or a["slots"]!=spec["slots"] or not a["nanite"] or a["triangles"]<1
            or a["asset"]!="/Game/Environment/Buildings/Meshes/"+name+"."+name):
            raise ValueError("Inconsistent model "+name)
        low,high=np.array(spec["bounds"])*100
        np.testing.assert_allclose([a["min_cm"],a["max_cm"]],[[low[0],-high[1],low[2]],[high[0],-low[1],high[2]]],
                                   atol=.1,rtol=0)
        mats=[]
        for slot in a["slots"]:
            part="MI_Court_Cottage" if k=="village_cottage" and slot=="Glass" else "M_Court_"+k+"_"+slot
            mats.append("/Game/Bench/Field/Homes/"+part+"."+part)
        if a["materials"]!=mats:
            raise ValueError("Incorrect material "+name)
    levels=read(ROOT/"data/maps/greybox_01/map.json")["features"]
    buildings={f["id"] for f in levels if f["type"]=="building"}
    hashes=read(root/"runtime.json")["signatures"]
    counts=[]
    for control in (True,False):
        stage="Control" if control else "Homes"
        src=folder(root,control)
        text=(src/(stage+".log")).read_text(errors="replace")
        counts.append(drawn(text,control,buildings))
        must=("Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)",
              "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)",
              "LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45",
              "LightRig lowsun pitch=-27 yaw=59 sky=4 angle=1.8 ev=12.45",
              "LightRig lowsun pitch=-27 yaw=132 sky=4 angle=1.8 ev=12.45","Battle view done:")
        if any(item not in text for item in must) or re.search(r": Error:|LogMaterial: Warning|does not fit its polygon",text):
            raise ValueError("Wrong scenario or model "+stage)
        for n,f in (("runtime",CORE[3]),("game","Config/DefaultGame.ini")):
            if signature(src,"",n)!=hashes[f]:
                raise ValueError("Check build "+stage)
    differences={}
    for pose in POSES:
        check_camera(read(work/(pose+".json")),read(work/"Control"/(pose+".json")),pose)
        if pose.endswith("Sun"):
            original=read(work/(pose[:-3]+".json"))
            check_camera(dict(original,ev100=12.45,light_preset="lowsun"),read(work/(pose+".json")),pose)
        frames=[]
        for control in (False,True):
            path=shot(root,pose,control)
            if not control and path.stat().st_mtime_ns<(work/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale "+str(path))
            if valid:
                valid(path,(1920,1080))
            with Image.open(path) as im:
                frames.append(np.array(im.convert("RGB"),np.int16))
        delta=np.max(np.abs(frames[0]-frames[1]),axis=2)>25
        x,y={40:(464,277),90:(213,167),150:(132,97)}.get(GAME.get(pose,(0,0))[1],(758,392))
        changed=int(delta[540-y:540+y,960-x:960+x].sum())
        differences[pose]=changed
        if changed< (240 if pose in GAME else 1250):
            raise ValueError("No visible model change "+pose)
    print("PASS Battle model counts",counts,"17 camera pairs",differences)
    return differences


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
