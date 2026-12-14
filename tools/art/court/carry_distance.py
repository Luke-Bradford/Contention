"""Sample the pack centres and compare changes inside a fixed rectangle at each camera height."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from carry_check import WORK,RECIPE,VIEWS,RUNS,HERE,capture,frame,read,digest,staged
from carry_project import UNIFORMS,TEAMS
from fabric_skin import matrix
from cuff_distance import REGIONS,count
from gallery import valid


def centre(actor,samples):
    ref=actor["ref"]
    team=actor["person"]["team"]
    bones=samples["skeleton"]
    frames=samples["clips"]["Walk"]["frames"]
    idx=list(bones).index("spine_03")
    j=round(ref["phase"]*len(frames))%len(frames)
    change=matrix(frames[j])[idx]@np.linalg.inv(matrix(list(bones.values()))[idx])
    anchor=[0.,-24.,125.,1.] if team=="adc" else [0.,-28.,117.,1.]
    x,y,z,_=change@anchor
    angle=np.deg2rad(ref["yaw"])
    c,s=np.cos(angle),np.sin(angle)
    return np.array(ref["pose"])+[c*x-s*y,s*x+c*y,z]


def project(point,meta):
    if meta["output_size"]!=[1920,1080] or meta["fov_axis"]!="horizontal" or abs(meta["roll_deg"])>.001:
        raise ValueError("Camera format")
    pitch,yaw,hfov=np.deg2rad([meta[k+"_deg"] for k in ("pitch","yaw","fov_h")])
    forward=np.array([np.cos(pitch)*np.cos(yaw),np.cos(pitch)*np.sin(yaw),np.sin(pitch)])
    right=np.array([-np.sin(yaw),np.cos(yaw),0.])
    up=np.cross(forward,right)
    d=point-np.asarray(meta["eye_world_cm"])
    if d@forward<=0:
        raise ValueError("Point behind camera")
    return np.array([960.,540.])+960./np.tan(.5*hfov)/(d@forward)*np.array([d@right,-d@up])


def sample(base,meta,height,anchors):
    # Small square. It may include tied-on objects, shoulders or a little ground.
    by_team={t:[] for t in TEAMS}
    radius={40:3,90:1}[height]
    rows={}
    x0,y0,x1,y1=REGIONS[height]
    for uid,point in anchors.items():
        x,y=map(int,np.floor(project(point,meta)))
        if not x0+radius<=x<x1-radius or not y0+radius<=y<y1-radius:
            raise ValueError((uid,x,y))
        rgb=base[y-radius:y+radius+1,x-radius:x+radius+1].mean(axis=(0,1))
        value=round(float(rgb@[.2126,.7152,.0722]),2)
        by_team[uid.split("/")[0]].append(value)
        rows[uid]=dict(centre=[x,y],mean_rgb=rgb.round(2).tolist(),luma=value)
    if any(len(v)!=3 for v in by_team.values()):
        raise ValueError("Need three figures per side")
    return dict(sample_width=radius*2+1,people=rows,luma=by_team,
                mean_gap=round(float(np.mean(by_team["adc"])-np.mean(by_team["edp"])),2),
                edge_gap=round(min(by_team["adc"])-max(by_team["edp"]),2))


def measure():
    paths=[Path(__file__).resolve(),RECIPE,HERE/"fabric_skin.py",HERE/"cuff_distance.py",HERE/"carry_check.py"]
    poses={t:UNIFORMS/(t+"_poses.json") for t in TEAMS}
    paths.extend(poses.values())
    samples={k:read(p) for k,p in poses.items()}
    for mode in RUNS:
        capture(mode)
        paths.append(WORK/mode/"fit.json")
    cast=read(WORK/"Individual/fit.json")["actors"]
    anchors={a["person"]["id"]:centre(a,samples[a["person"]["team"]]) for a in cast}
    results={}
    for height,box in REGIONS.items():
        x,y,u,v=box
        for light in ("","Sun"):
            k=f"game{height}"+light
            def shot(mode):
                path,meta=frame(mode,k,valid)
                paths.extend([path,path.parent/(k+".json")])
                with Image.open(path) as im:
                    return meta,np.array(im.convert("RGB"))
            meta,base=shot("Individual")
            current=sample(base,meta,height,anchors)
            results[k]=dict(box=box,current=current)
            for key,mode in [("pack","Reference"),("kit","Control")]:
                other,rgb=shot(mode)
                staged.camera(k,meta,other,VIEWS)
                diff=count(base,rgb,box)
                diff["flanks20"]=[count(base,rgb,(x+d,y,u+d,v))["above20"] for d in (x-u,u-x)]
                diff["comparison"]=sample(rgb,meta,height,anchors)
                results[k][key]=diff
                print(k,key,diff["above20"],diff["flanks20"],"mean gap",diff["comparison"]["mean_gap"],
                      current["mean_gap"],"edge gap",diff["comparison"]["edge_gap"],current["edge_gap"])
    results["inputs"]={str(p):digest(p) for p in paths}
    (WORK/"distance.json").write_text(json.dumps(results,indent=1))


if __name__=="__main__":
    measure()
