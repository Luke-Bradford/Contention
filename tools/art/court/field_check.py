"""Keep comparisons on the same Battle executable, placement and actual cameras."""
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from field_kit import COUNTS,stable_hash
from field_snapshot import FIELD,ROOT,CORE,HOUSE,verify,digest
from roof_kit import SELECTION

GAME=("40","90","150")
FRONT=("40","ridge","yard","gate","garage","drive")
ELEVATION=("yard","approach","wall","drain","door","gable")
PORCH=ELEVATION+("weststore","eaststore","crossing","street")
COMMON=GAME+("ridge","yard","lane","west")
CAMERAS={k:COMMON+(("garage","drive","store","coop","lean") if k in ("Stock","Yards")
                  else ("sun","wash","run","shed")) for k in ("Stock","Yards",*SELECTION)}
SLOTS={"privy_w1":1,"garage_w1":2,"hen_house_w3":0,"garage_e1":1,"privy_e3":2,"lean_to_e4":0}
NAMES={f"SM_prop_{name}_{i}" for name,n in COUNTS.items() for i in range(n)}


def read(path):
    return json.loads(path.read_bytes())


def signature(root,key,stage):
    return (root/key/(stage+".sha256")).read_text(encoding="utf-8-sig").strip().lower()


def file(root,key,view):
    if view.startswith("porch/"):
        name=view.split("/")[1]
        return root/key/"Porch"/f"{key}_{PORCH.index(name)+1:02}_{name}.png"
    if view.startswith("front/"):
        name=view.split("/")[1]
        return root/key/"Front"/f"{key}_{FRONT.index(name)+1:02}_{name}.png"
    return root/key/f"{key}_{CAMERAS[key].index(view)+1:02}_{view}.png"


def assignments(data):
    plan=read(data/"dressing.json")
    features=read(data/"map.json")["features"]
    return {f["id"]:stable_hash(f["id"],plan["seed"])%COUNTS[f["asset"]]
            for f in features if f.get("asset") in COUNTS}


def camera(a,b,view,preset="lowsun"):
    for key in ("eye_sim_m","eye_world_cm","eye_z_m","pitch_deg","yaw_deg","roll_deg","fov_h_deg",
                "height_above_ground_m","output_size","ev100","screen_percentage"):
        if not np.allclose(a[key],b[key],atol=.002 if key=="eye_world_cm" else .0001,rtol=0):
            raise ValueError(f"Different camera {view} {key}")
    ev={"overcast":11.85,"lowsun":12}[preset]
    expected=dict(output_size=[1920,1080],light_preset=preset,screen_percentage=100,
                  scalability_level=2,dynamic_resolution_mode=0,frozen=view not in GAME)
    if abs(a["ev100"]-ev)>.0001 or any(a[k]!=v for k,v in expected.items()):
        raise ValueError("Changed capture settings "+view)
    if view in GAME:
        target=[int(view),106,50,{"40":-42.1778,"90":-50,"150":-52.8}[view]]
        actual=[a["height_above_ground_m"],a["yaw_deg"],a["fov_h_deg"],a["pitch_deg"]]
        if not np.allclose(actual,target,atol=.05,rtol=0):
            raise ValueError(f"Game camera moved {view} {actual}")


def bindings(root,key):
    log=(root/key/"Import.log").read_text(errors="replace")
    if "Field trial imported "+key not in log or re.search(r"degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning",log):
        raise ValueError("Import report failed "+key)
    specs=read(root/"Build/props.json") if key=="Yards" else {key:read(root/"Build"/(key+".json"))}
    result=read(root/key/"bindings.json")
    if set(result)!=(NAMES if key=="Yards" else {key}) or set(result)!=set(specs):
        raise ValueError("Incomplete "+key)
    sizes=read(ROOT/"data/maps/greybox_01/dressing.json")["assets"]
    for name,spec in specs.items():
        data=result[name]
        folder="Dressing" if key=="Yards" else "Buildings"
        asset=spec["name"]
        if key=="Yards":
            low,high=sizes[spec["asset"]]["height_m"]
            if not low<=spec["size"][2]<=high or not low<=data["max_cm"][2]/100<=high:
                raise ValueError("Outside dressing height "+asset)
        else:
            if asset!="SM_village_house_1" or spec["variant"]!=SELECTION[key] or spec["tiles"]!=2398:
                raise ValueError("Wrong roof variant "+asset)
            source=read(root.parent/"Brodek/SM_Brodek_Intact.json")
            if source["openings"]!=spec["openings"] or source["source_sha256"]!=spec["source_sha256"]:
                raise ValueError("Wrong house source "+asset)
            np.testing.assert_allclose(spec["centroid_map_m"],source["centroid_map_m"],rtol=0,atol=.0001)
            np.testing.assert_allclose(spec["polygon_map_m"],source["polygon_map_m"],rtol=0,atol=.0001)
            # The workshop's metal hood projects past the eave. The underlying
            # map polygon and entrance stay fixed. Combine surveyed extents.
            decor=read(root.parent/"Brodek"/("SM_Brodek_"+SELECTION[key]+".json"))
            expected=[np.minimum(source["bounds"][0],decor["bounds"][0]),
                      np.maximum(source["bounds"][1],decor["bounds"][1])]
            np.testing.assert_allclose(spec["bounds"],expected,rtol=0,atol=.001)
        np.testing.assert_allclose([*spec["pivot_m"],data["min_cm"][2]],0,atol=.01)
        if (data["asset"]!=f"/Game/Environment/{folder}/Meshes/{asset}.{asset}" or not data["nanite"]
            or data["slots"]!=spec["slots"] or data["triangles"]<1 or len(data["materials"])!=len(data["slots"])):
            raise ValueError("Unexpected UE asset "+name)
        for slot,material in zip(data["slots"],data["materials"]):
            if key=="Yards":
                part="M_Court_Yard"+slot if slot in ("Gap","Wire") else "MI_"+name+"_"+slot
            elif slot in ("LimeRender","CastMineral","PaintedJoinery"):
                part="MI_"+key+"_"+("Joinery" if slot=="PaintedJoinery" else slot)
            elif slot.startswith("Cap"):
                part="M_Court_CapGap" if slot=="CapGap" else "MI_"+key+"_"+slot
            elif slot=="Pantile":
                part="M_Court_Loft_Pans" if key=="Loft" else "M_Court_PanClay"
            elif slot=="OpaqueGlazing":
                part="MI_Court_"+SELECTION[key]
            else:
                part="MI_B_village_house_1_"+slot
            if not material.endswith("/"+part+"."+part):
                raise ValueError("Unexpected material "+material)
        for path in (root/"Build"/(name+".fbx"),root/"Build"/spec["mask"]):
            if path.stat().st_mtime_ns>(root/key/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale import "+name)
        if key in SELECTION:
            materials=read(root/key/"finish.json")
            required={"wall_material.py","import_field.py",key+".fbx","T_Rain"+key+".uasset",
                      "T_Coat"+key+".uasset","M_Court_"+key+"_Joinery.uasset","MI_"+key+"_LimeRender.uasset",
                      "M_Court_Loft_Pans.uasset" if key=="Loft" else "M_Court_PanClay.uasset"}
            if not required<={Path(path).name for path in materials}:
                raise ValueError("Missing surface inputs "+key)
            if any(digest(Path(path))!=expected for path,expected in materials.items()):
                raise ValueError("Stale surface or mesh "+key)
            report=read(root/"Build/weather.json")
            if report["source"]!=spec["source_sha256"] or report["survey"]!=digest(root/"Build/walls.json"):
                raise ValueError("Different wall or source "+key)
            for channel in ("Rain","Coat"):
                path=root/"Build"/(channel+key+".png")
                if digest(path)!=report["masks"][path.name] or path.stat().st_mtime_ns>(root/key/"bindings.json").stat().st_mtime_ns:
                    raise ValueError("Check the weather bake "+path.name)
    return result


def frame_delta(root,first,second,view):
    def pixels(key):
        with Image.open(file(root,key,view)) as im:
            return np.asarray(im.convert("RGB"),dtype=np.int16)
    diff=np.max(np.abs(pixels(first)-pixels(second)),axis=2)
    # Exclude grass at the edge and moving soldiers. This checks a visible
    # difference in the central area. It cannot score realism or model quality.
    x,y={"40":(450,247),"90":(252,128),"150":(182,88)}.get(view,(510,324))
    return int((diff[540-y:540+y,960-x:960+x]>25).sum())


def check(root=FIELD,valid=None):
    from weather_check import audit
    verify()
    audit(root/"Build")
    if assignments(ROOT/"data/maps/greybox_01")!=SLOTS:
        raise ValueError("Dressing plan changed. Recheck placement.")
    doc=read(root/"snapshot.json")
    hashes=read(root/"runtime.json")["signatures"] if (root/"runtime.json").exists() else doc["signatures"]
    original=doc["signatures"][HOUSE]
    qa=read(root/"Build/readback.json")
    checked=NAMES|set(SELECTION)
    if (root/"Build/states.json").exists():
        checked|={"Granary_s1","Granary_s2"}
    if set(qa)!=checked or any(v!=[{},{}] for v in qa.values()):
        raise ValueError("Blender UV readback failed")
    seen={}
    variants=set()
    for key,shots in CAMERAS.items():
        folder=root/key
        text=(folder/(key+".log")).read_text(errors="replace")
        counts=(39,6) if key=="Stock" else (45,0)
        required=("Battle started on greybox_01, scenario slice (seed 1, data hash ",
                  "Map view: props 45 (%d dressed, 5 of them civilian cars, %d grey)"%counts,
                  "building village_house_1 (house_rendered, 2 floors, state 0): run-20 model",
                  "Battle view done:","LightRig lowsun: sun 55000 lux pitch -16")
        if any(word not in text for word in required) or re.search(r": Error:|LogMaterial: Warning",text):
            raise ValueError("Check Battle log "+key)
        version=re.search(r"scenario slice .*?data hash (\w+)",text).group(1)
        if key=="Stock":
            data_hash=version
        if version!=data_hash or signature(root,key,"runtime")!=hashes[CORE[3]]:
            raise ValueError("Different game or scenario "+key)
        settings="Config/DefaultGame.ini"
        if signature(root,key,"game")!=hashes.get(settings,doc["signatures"].get(settings)):
            raise ValueError("Different game configuration "+key)
        mesh=signature(root,key,"capture")
        if key!="Stock":
            bindings(root,key)
            if signature(root,key,"import")!=mesh:
                raise ValueError("Wrong import "+key)
        if key in SELECTION:
            if mesh==original or mesh in variants:
                raise ValueError("Unexpected house "+key)
            variants.add(mesh)
        elif mesh!=original:
            raise ValueError("Wrong control "+key)
        for view in shots:
            path=file(root,key,view)
            if valid:
                valid(path,(1920,1080))
            if key!="Stock" and path.stat().st_mtime_ns<(folder/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale screenshot "+str(path))
            a=read(folder/(view+".json"))
            camera(a,seen.setdefault(view,a),view)
    changed={}
    for a,b,views in (("Stock","Yards",CAMERAS["Yards"][7:]),("Yards","Loft",GAME),
                     ("Yards","Granary",GAME),("Loft","Granary",GAME+("ridge","yard","sun"))):
        counts={v:frame_delta(root,a,b,v) for v in views}
        if any(n<100 for n in counts.values()):
            raise ValueError(f"Difference too small for {a} / {b} {counts}")
        changed[a+" / "+b]=counts
    for key in SELECTION:
        folder=root/key/"Front"
        text=(folder/(key+".log")).read_text(errors="replace")
        required=("Battle started on greybox_01, scenario slice (seed 1, data hash "+data_hash,
                  "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)",
                  "building village_house_1 (house_rendered, 2 floors, state 0): run-20 model",
                  "LightRig lowsun pitch=-25 yaw=123 sky=3.8 angle=1.5 ev=12",
                  "LightRig lowsun: sun 55000 lux pitch -25, sky 3.80, fog 0.0080, EV100 12.0",
                  "Battle view done:")
        if any(s not in text for s in required) or re.search(r": Error:|LogMaterial: Warning",text):
            raise ValueError("Check lighting run "+key)
        if any(signature(root,key,n)!=signature(root,key+"/Front",n) for n in ("game","capture","runtime")):
            raise ValueError("Different model or game in front lighting "+key)
        for view in FRONT:
            a=read(folder/(view+".json"))
            camera(a,seen.setdefault(view,a),view)
            path=file(root,key,"front/"+view)
            if valid:
                valid(path,(1920,1080))
            if path.stat().st_mtime_ns<(root/key/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale front view "+str(path))
    front={v:frame_delta(root,"Loft","Granary","front/"+v) for v in FRONT[:4]}
    if min(front.values())<100:
        raise ValueError("No change in front lighting")
    changed["Front"]=front
    for key in SELECTION:
        folder=root/key/"Porch"
        text=(folder/(key+".log")).read_text(errors="replace")
        required=("Battle started on greybox_01, scenario slice (seed 1, data hash "+data_hash,
                  "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey)",
                  "building village_house_1 (house_rendered, 2 floors, state 0): run-20 model",
                  "LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.85",
                  "LightRig overcast: sun 1500 lux pitch -32, sky 7.00","Battle view done:")
        if any(s not in text for s in required) or re.search(r": Error:|LogMaterial: Warning",text):
            raise ValueError("Check cloudy lighting run "+key)
        if any(signature(root,key,n)!=signature(root,key+"/Porch",n) for n in ("game","capture","runtime")):
            raise ValueError("Different house or game in cloudy lighting "+key)
        for view in PORCH:
            a=read(folder/(view+".json"))
            camera(a,seen.setdefault("cloud/"+view,a),view,"overcast")
            original={"yard":"yard","weststore":"garage","eaststore":"drive"}.get(view)
            if original:
                camera(a,dict(seen[original],light_preset="overcast",ev100=11.85),view,"overcast")
            path=file(root,key,"porch/"+view)
            if valid:
                valid(path,(1920,1080))
            if path.stat().st_mtime_ns<(root/key/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale porch view "+str(path))
    cloudy={v:frame_delta(root,"Loft","Granary","porch/"+v) for v in ELEVATION}
    if min(cloudy.values())<100:
        raise ValueError("No change in cloudy lighting")
    changed["Porch"]=cloudy
    # Keep the house behind the garage out of the measurement. These boards and
    # lights must not acquire a new appearance when the neighbouring house changes.
    def garage(house,view):
        with Image.open(file(root,house,"porch/"+view)) as im:
            return np.asarray(im.convert("RGB"),dtype=np.int16)[410:800,730:1280]
    for view in ("weststore","eaststore"):
        diff=np.abs(garage("Loft",view)-garage("Granary",view))
        if (np.max(diff,axis=2)>25).mean()>.01:
            raise ValueError("Garage changed with house "+view)
    if (np.max(np.abs(garage("Loft","weststore")-garage("Loft","eaststore")),axis=2)>25).mean()<.1:
        raise ValueError("Expected two different garage views")
    print("PASS Battle",data_hash,sum(map(len,CAMERAS.values()))+(len(FRONT)+len(PORCH))*len(SELECTION),"frames",changed)
    return changed


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
