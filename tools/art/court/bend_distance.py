"""Measure the bag independently, then check it with the final legs and with repeated kit."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
from carry_distance import centre,sample,count,REGIONS,UNIFORMS,valid
from bend_check import (TEAMS,HERE,WORK,SOURCE,canvas,RECIPE,VIEWS,staged,carry,prior,read,digest,frame,capture)

SHOTS=(("original",prior.SOURCE,"Individual"),("cover",canvas.WORK,"Individual"),
       ("refitted",WORK,"Individual"),("repeated",WORK,"Control"))


def measure(include_control=True):
    files=[Path(__file__).resolve(),RECIPE,carry.RECIPE,HERE/"bend_check.py",HERE/"fabric_skin.py",HERE/"stride_check.py",
           HERE/"carry_distance.py",HERE/"cuff_distance.py",HERE/"canvas.ush"]
    poses={t:UNIFORMS/(t+"_poses.json") for t in TEAMS}
    files.extend(poses.values())
    samples={k:read(p) for k,p in poses.items()}
    series=SHOTS if include_control else SHOTS[:-1]
    for name,work,mode in series:
        if work==prior.SOURCE:
            carry.capture(mode)
        else:
            capture(mode,work)
        files.append(work/mode/"fit.json")
    cast=read(SOURCE/"Individual/fit.json")["actors"]
    anchors={a["person"]["id"]:centre(a,samples[a["person"]["team"]]) for a in cast}
    rows={}
    for h,box in REGIONS.items():
        for suffix in ("","Sun"):
            key=f"game{h}"+suffix
            images={}
            metrics={}
            for name,work,mode in series:
                p,m=frame(valid,key,mode,work)
                files.extend([p,p.parent/(key+".json")])
                if not images:
                    base=m
                staged.camera(key,base,m,VIEWS)
                with Image.open(p) as pic:
                    rgb=np.array(pic.convert("RGB"))
                images[name]=rgb
                metrics[name]=sample(rgb,m,h,anchors)
            for name in ("cover","refitted"):
                if metrics[name]["edge_gap"]<=0 or metrics["original"]["edge_gap"]>=0:
                    raise ValueError("Inspect "+key+" for overlap")
            for label,a,b in (("fabric","original","cover"),("legs","cover","refitted"),("kit","refitted","repeated")):
                if b not in images:continue
                x,y,u,v=box
                diff=count(images[a],images[b],box)
                diff["flanks20"]=[count(images[a],images[b],(x+d,y,u+d,v))["above20"] for d in (x-u,u-x)]
                metrics[label]=diff
            rows[key]=metrics
            print(key,"edge gap",*[metrics[n]["edge_gap"] for n,_,_ in series],
                  "changes",*[metrics[k]["above20"] for k in ("fabric","legs","kit") if k in metrics])
    if include_control:
        rows["inputs"]={str(p):digest(p) for p in files}
        (WORK/"distance.json").write_text(json.dumps(rows,indent=1))
    return rows


if __name__=="__main__":measure()
