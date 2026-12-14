"""Validate matched skyline captures, door routes and asset bindings."""
from dataclasses import asdict
import json,math,re
from pathlib import Path
import numpy as np
from PIL import Image
from sky_project import WORK,DAY,BUILD,COPY,CORE,INDEX,DEST,LEVEL,MODES,HERE,read,check as project,digest
from skyline import LOTS
from sky_paths import PATHS
from field_check import signature
from day_check import LOOKS,LIGHTS,SETTINGS,camera
from front_check import BAD
import works

POSES=(*LOOKS["City"]["poses"],"district150","gardens90","yards","west","stair","mill","estate",
       "crown","balcony","roof","gable")
ASSET="/Game/"+DEST.removeprefix("Content/")+"/"


def shot(mode,light,pose):
    n=LIGHTS.index(light)*len(POSES)+POSES.index(pose)+1
    return WORK/mode/f"{mode}_{n:02}_{light}_{pose}.png"


def distance(pt,a,b):
    x,y=pt[0]-a[0],pt[1]-a[1]
    u,v=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,(x*u+y*v)/(u*u+v*v)))
    return math.hypot(x-t*u,y-t*v)


def graph(paths):
    links={}
    edges=[]
    for route in paths:
        for a,b in zip(route,route[1:]):
            if math.dist(a,b)<.1:
                raise ValueError("Short path")
            links.setdefault(a,set()).add(b)
            links.setdefault(b,set()).add(a)
            edges.append((a,b))
    road={k for k in links if 19<=k[1]<=25}
    visited=set()
    while road:
        step=road.pop()
        visited.add(step)
        road.update(links[step]-visited)
    if not visited or visited!=set(links):
        raise ValueError("Disconnected path")
    return edges


def routes(assets,baseline):
    edges=graph(PATHS)
    steps={}
    for name,row in assets.items():
        p=row["plot"]
        x,y=p["xy"]
        c,s=((1,0),(0,1),(-1,0),(0,-1))[-p["yaw"]//90%4]
        for key,o in row["sites"].items():
            if o["kind"]!="H" or o["rect"][2]>1:
                continue
            a,b,_=o["centre"]
            u,v=((0,-1),(1,0),(0,1),(-1,0))[o["side"]]
            a+=1.91*u
            b+=1.91*v
            pt=(x+c*a-s*b,y+s*a+c*b)
            if min(distance(pt,*edge) for edge in edges)>.56:
                raise ValueError("Missing landing "+name+"/"+key)
            steps[name+"/"+key]=pt
    if len(steps)!=14:
        raise ValueError("Recheck ground storeys")
    trees=[(t[0]/100,-t[1]/100) for key,t,_ in baseline if "winter_" in key]
    clearance=min(distance(pt,*edge) for pt in trees for edge in edges)
    if clearance<1.01:
        raise ValueError("Tree at path "+str(clearance))
    # Keep the walking strip clear of building walls and the long concrete fence.
    boundaries=[(15,30,40.98,30.2)]
    for k,x,y,yaw in works.PLOTS:
        w,d=works.NEIGHBOURS["SM_"+k][:2]
        if yaw%180:
            w,d=d,w
        boundaries.append((x-w/2,y-d/2,x+w/2,y+d/2))
    for a,b in edges:
        for x0,y0,x1,y1 in boundaries:
            if max(a[0],b[0])<x0-.74 or min(a[0],b[0])>x1+.74 or max(a[1],b[1])<y0-.74 or min(a[1],b[1])>y1+.74:
                continue
            raise ValueError("Path crossed wall "+str((a,b,x0,y0,x1,y1)))
    print("PASS",len(steps),"landings",len(edges),"links, closest tree pivot",round(clearance,2),"m")


def verify_assets():
    project()
    r=read(WORK/"Blocks/report.json")
    baseline=read(DAY/"street.json")["meshes"]
    models=read(BUILD/"plots.json")
    assets=models["assets"]
    if (signature(WORK,"Blocks","report")!=digest(WORK/"Blocks/report.json") or
        r["map"]!=digest(COPY/LEVEL) or r["script"]!=digest(HERE/"sky_import.py") or
        digest(BUILD/"verified.json")!=r["inputs"]):
        raise ValueError("Re-import the skyline")
    for f,sha in read(BUILD/"verified.json").items():
        if digest(Path(f))!=sha:
            raise ValueError("Changed "+f)
    for f,sha in r["files"].items():
        if digest(COPY/f)!=sha:
            raise ValueError("Changed "+f)
    if r["compression"]!={"T_Yard"+p.name+k:"normal" if k=="Normal" else "masks"
                          for p in LOTS for k in ("Normal","Relief","Wear")}:
        raise ValueError("Check textures")
    expected=baseline.copy()
    for p in LOTS:
        name="SM_Yard"+p.name
        row=assets[name]
        change=r["changes"][name]
        old,new=change["before"],change["after"]
        x,y=p.xy
        if (row["plot"]!=json.loads(json.dumps(asdict(p))) or tuple(row["tint"])!=p.tint or
            not old[0].endswith(".SM_"+p.original) or new[0]!=ASSET+name+"."+name or new[1]!=old[1] or
            new[1]!=[100*x,-100*y,round(works.grade(x,y)*100,4),0,0,p.yaw,1,1,1] or
            set(row["sites"])!=set(row["glazed"]) or
            not any(k.startswith(ASSET+"MI_Yard"+p.name+"_") for k in new[2])):
            raise ValueError("Unexpected placement "+name)
        expected.remove(old)
        expected.append(new)
    paths,=[k for k in r["meshes"] if k[0]==ASSET+"SM_CourtPaths.SM_CourtPaths"]
    if paths[1]!=[0,0,0,0,0,0,1,1,1] or r["meshes"]!=sorted(expected+[paths]):
        raise ValueError("Different surrounding street")
    routes(assets,baseline)
    return r


def key(pose):
    return re.sub("^(district|gardens)","game",pose)


def verify_log(text):
    if re.search(BAD,text) or "Battle view done:" not in text or "LogExit: Exiting." not in text:
        raise ValueError("Check skyline game log")
    order=re.findall(r"CameraWrite: [^\r\n]+/([a-zA-Z0-9_]+)\.json ",text)
    if (order!=[l+"_"+p for l in LIGHTS for p in POSES] or
        text.count("taken with size: 1920 x 1080")!=len(order) or text.count("CameraGame: ")!=10):
        raise ValueError("Camera sequence changed")
    applied=re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",text)
    if applied!=["overcast"]+[LOOKS[k]+" "+LOOKS["City"][k] for k in LIGHTS]:
        raise ValueError("Unexpected lighting")


def changed(pose,light):
    def pixels(mode):
        with Image.open(shot(mode,light,pose)) as f:
            return np.asarray(f.convert("RGB"),dtype=np.int16)
    return (np.max(np.abs(pixels("Control")-pixels("Blocks")),axis=2)>25).mean()


def check(valid):
    r=verify_assets()
    for mode in MODES:
        root=WORK/mode
        for stage,path in (("script",HERE/"skyline.ps1"),("settings",SETTINGS),("runtime",COPY/CORE[3])):
            if signature(WORK,mode,stage)!=digest(path):
                raise ValueError("Recapture "+mode+" for "+stage)
        if signature(WORK,mode,"map")!=(r["map"] if mode=="Blocks" else read(INDEX)["files"][LEVEL][0]):
            raise ValueError("Wrong map "+mode)
        verify_log((root/(mode+".log")).read_text(encoding="utf-8-sig"))
        for light in LIGHTS:
            for pose in POSES:
                meta=root/f"{light}_{pose}.json"
                frame=shot(mode,light,pose)
                valid(frame,(1920,1080))
                if (frame.stat().st_mtime_ns<meta.stat().st_mtime_ns or
                    mode=="Blocks" and meta.stat().st_mtime_ns<(root/"report.json").stat().st_mtime_ns):
                    raise ValueError("Stale "+str(frame))
                ref=DAY/"City" if pose in LOOKS["City"]["poses"] else WORK/"Control"
                camera(read(ref/("cloud_"+pose+".json")),read(meta),"City",light,key(pose))
    for light in LIGHTS:
        for pose in ("district150","gardens90","game150","row","stair","crown","balcony"):
            d=changed(pose,light)
            if d<.01:
                raise ValueError("Check "+pose+" for visible changes")
            print(light,pose,f"{d:.1%} changed")
    print("PASS",len(MODES)*len(LIGHTS)*len(POSES),"matched views")


if __name__=="__main__":
    from gallery import valid
    check(valid)
