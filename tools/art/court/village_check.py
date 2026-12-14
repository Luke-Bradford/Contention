"""Verify the isolated Brodek shots, including which north-wall site changed."""
from pathlib import Path
import json
import re

import numpy as np
from PIL import Image

from village_sections import STATES
from variation import seed

EXTRAS=("Sage","Ochre")
RUNS=("Source","Matched",*STATES,*EXTRAS)
CAMERAS={key:("wall","house")+(("game40","game90","game150") if key in ("Source","Intact","Both",*EXTRAS) else ())
         +(("reveal","inside") if key in ("Intact","Open","Glass","Both") else ()) for key in RUNS}


def file(root,key,view):
    return root/key/f"{key}_{CAMERAS[key].index(view)+1:02}_{view}.png"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def deltas(a,b):
    return np.max(np.abs(a.astype(np.int16)-b.astype(np.int16)),axis=2)


def measure(a,b):
    delta=deltas(a,b)>25
    outside=np.ones_like(delta)
    for x in (516,1404):
        outside[324:1080,x-277:x+277]=False
    return {"pier":float(delta[489:711,411:621].mean()),
            "casement":float(delta[477:713,1319:1489].mean()),
            "elsewhere":float(delta[outside].mean())}


def check_changes(frames):
    values={k:measure(frames["Intact"],frames[k]) for k in ("Chipped","Glass","Open","Both")}
    for state,zones in values.items():
        expect=STATES[state]
        for key,changed in (("pier",expect[0]!="Pier"),("casement",expect[1]!="Casement")):
            if changed and zones[key]<.04 or not changed and zones[key]>.01:
                raise ValueError(f"Recheck {state} {key} {zones}")
        if zones["elsewhere"]>.007:
            raise ValueError(f"Change outside both regions {state} {zones}")
    return values


def grain(frame):
    # Interior crops on each side of the mullions. Skip rails, sills and reveals.
    patches=[frame[y:y+39,x:x+51].astype(float).mean(axis=2)
             for x in (129,238,749,867,1320,1412) for y in (534,635)]
    return float(np.mean([np.abs(np.diff(p,axis=1)).mean() for p in patches]))


def compare_windows(original,updated):
    before,after=grain(original),grain(updated)
    if before<1 or after>before*.55:
        raise ValueError(f"Window grain {before} to {after}")
    delta=deltas(original,updated)>25
    mask=np.zeros_like(delta)
    for x in (210,835,1391):
        for y in (0,600):
            mask[max(0,y-156):y+151,x-153:x+153]=True
    elsewhere=float(delta[~mask].mean())
    if elsewhere>.007:
        raise ValueError(f"Glass override changed the surrounding wall {elsewhere}")
    return dict(before=before,after=after,elsewhere=elsewhere)


def check(root,validate):
    imported=root/"Import.log"
    build_log=imported.read_text(encoding="utf8",errors="replace")
    if "Brodek art import complete" not in build_log or re.search(
            r"LogMaterial: Warning|: Error:|degenerate tangent bases|nearly zero bi-normals",build_log):
        raise ValueError("Incomplete Brodek import")
    for key in (*STATES,*EXTRAS):
        if f"Brodek windows {key} ['Shell'" not in build_log:
            raise ValueError("Missing glass override "+key)
    bindings=read(root/"bindings.json")
    spec=read(root/"parts.json")
    if spec["variants"]!={key:list(pair) for key,pair in STATES.items()} or set(spec["fronts"])!=set(EXTRAS):
        raise ValueError("Re-export the current variants")
    for key in EXTRAS:
        offset=seed(spec["fronts"][key]["key"],"windows")%4096/4096
        if f"Brodek household {key} {offset}" not in build_log:
            raise ValueError("Wrong household offset "+key)
    for key,item in spec["components"].items():
        for suffix in (".fbx",".json"):
            if (root/(item["name"]+suffix)).stat().st_mtime>imported.stat().st_mtime:
                raise ValueError("New export after import "+key)
        if key not in ("Yard","Srgb") and item["vertex_encoding"]!="LINEAR":
            raise ValueError("Check vertex colour encoding "+key)
        info=bindings[key]
        mats=[item["material_folder"]+"/"+item["material_prefix"]+slot for slot in item["slots"]]
        if (not info["nanite"] or info["slots"]!=item["slots"] or
                info["materials"]!=[p+"."+p.split("/")[-1] for p in mats]):
            raise ValueError("Brodek material mismatch "+key)
    cams={}
    frames={}
    for key in RUNS:
        log=(root/key/(key+".log")).read_text(encoding="utf8",errors="replace")
        camera=read(root/key/"camera.json")
        actual=(*camera["eye_sim_m"],camera["eye_z_m"],camera["pitch_deg"],
                camera["yaw_deg"],camera["fov_h_deg"],camera["ev100"])
        if (not np.allclose(actual,(493,478.3,2.35,-3,90,55,12.1),rtol=0,atol=.001)
                or not camera["frozen"] or camera["output_size"]!=[1920,1080]
                or camera["light_preset"]!="lowsun" or camera["scalability_level"]!=3
                or camera["screen_percentage"]!=100 or camera["dynamic_resolution_mode"]):
            raise ValueError("Camera or light settings differ "+key)
        seq=CAMERAS[key]
        exposures=re.findall(r"Contention\.LightRig lowsun: [^\n]*EV100 ([.0-9]+)",log)
        if exposures!=(["12.1","10.1"] if "inside" in seq else ["12.1"]):
            raise ValueError(f"Check {key} exposures {exposures}")
        if ("Texture streaming: Disabled" not in log or re.search(r"LogMaterial: Warning|: Error:",log)
                or log.count("taken with size: 1920 x 1080")!=len(seq)):
            raise ValueError("Check Brodek "+key)
        rows=re.findall(r"Contention\.Camera(?:Match|Game): [^\n]+",log)
        if len(rows)!=len(seq):
            raise ValueError(f"Camera count {key}")
        for label,cam in zip(seq,rows):
            if cam!=cams.setdefault(label,cam):
                raise ValueError("Camera differs "+label)
            path=file(root,key,label)
            validate(path,(1920,1080))
            if path.stat().st_mtime<imported.stat().st_mtime:
                raise ValueError("Out of date "+str(path))
            if label=="wall":
                with Image.open(path) as image:
                    frames[key]=np.asarray(image.convert("RGB"))
    stats=check_changes(frames)
    for key in EXTRAS:
        if f"Brodek test saved {key} ['Shell', 'Pier', 'Casement', '{key}']" not in build_log:
            raise ValueError("Changed base house "+key)
        stats[key]=float((deltas(frames["Intact"],frames[key])>25).mean())
        if stats[key]<.035:
            raise ValueError("Frontage not visible "+key)
    stats["glass"]=compare_windows(frames["Matched"],frames["Intact"])
    stats["source_delta"]=float((deltas(frames["Source"],frames["Matched"])>25).mean())
    print("North wall",json.dumps(stats,indent=1))
    if stats["source_delta"]>.015:
        raise ValueError("Rebuilt wall drifted from the installed mesh")
    return stats


if __name__=="__main__":
    from gallery import valid,COURT
    check(COURT/"Brodek",valid)
