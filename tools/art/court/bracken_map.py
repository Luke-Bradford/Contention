"""North-up Battle photography and building render audit for the main map control."""
import json,math,re
import numpy as np
from bracken_blade import TRIAL,ROOT,HERE,REPORT,digest,read,verify
from bracken_check import COVER,c
from gallery import BUILDINGS,SITE,refresh_review

FOLDER=ROOT/"Aerial"
PLAN=HERE/"bracken_map.json"
POSES=read(PLAN)
RECORD=FOLDER/"review.json"
MAP=TRIAL/"data/maps/greybox_01/map.json"
SCENE=MAP.with_name("scenario_slice.json")
MESHES=TRIAL/"Content/Environment/Buildings/Meshes"


def locations(m,scene,log,game=BUILDINGS,trial=MESHES):
    if m["size_m"]!=1024 or scene["map"]!=m["id"] or m["id"]!="greybox_01":raise ValueError("Battle map")
    buildings=[r for r in m["features"] if r["type"]=="building"]
    draws=re.findall(r"Map view: building (\w+) \([^\r\n]+?, state 0\): ([^\r\n]+)",log)
    n=len(buildings)
    ids=[b["id"] for b in buildings]
    if len(draws)!=n*2 or draws[:n]!=draws[n:] or [k for k,_ in draws[:n]]!=ids or len(set(ids))!=n:
        raise ValueError("Expected the same building placements at both loads")
    records=[]
    for b,(key,detail) in zip(buildings,draws[:n],strict=True):
        filename="SM_"+key+".uasset"
        existing=(game/filename).is_file()
        actual=(trial/filename).is_file()
        if (actual and detail!="run-20 model") or (not actual and not re.match(r"\d+ windows, \d+ entrances,",detail)):
            raise ValueError(("Draw does not match loaded asset",key,detail))
        records.append(dict(**b,mesh=existing,trialOnly=actual and not existing,authored=actual))
    return dict(size=m["size_m"],terrain=m["terrain"],features=m["features"],trees=m["trees"],relief=m["relief"],
                footprints=records,trialBuildings=sum(r["authored"] for r in records),points=scene["victory"]["points"])


def projection(k,info):
    t,_,pose=POSES[k]
    x,y,z,pitch,yaw,fov=map(float,pose.split())
    if (not info["frozen"] or info["output_size"]!=[1920,1080] or info["scalability_level"]!=2
        or info["light_preset"]!="lowsun" or info["dynamic_resolution_mode"]!=0
        or info["screen_percentage"]!=100 or info["height_above_ground_m"]<130):
        raise ValueError(("Camera",k))
    values=[*info["eye_sim_m"],info["eye_z_m"],info["pitch_deg"],info["yaw_deg"],info["roll_deg"],
            info["fov_h_deg"],info["ev100"]]
    np.testing.assert_allclose(values,[x,y,z,pitch,yaw,0,fov,12.2],rtol=0,atol=.005)
    if k=="horizon":return
    if yaw!=-90 or pitch!=-90:raise ValueError("Nadir only")
    # True only at the zero-height plane. Raised ground, crowns and roofs show parallax.
    w=2*z*math.tan(math.radians(fov/2))
    h=w*1080/1920
    return dict(id=k,x=x,y=1024-y,w=round(w,4),h=round(h,4))


def survey():
    d=FOLDER/"Sun"
    logs=d/"Sun.log"
    files=dict(inputs=REPORT,plan=PLAN,sky=HERE/"daylight.json",script=HERE/"bracken_map.ps1",
               runtime=TRIAL/"Binaries/Win64/UnrealEditor-Contention.dll")
    for label,path in files.items():
        if c.signature(FOLDER,"Sun",label)!=digest(path):raise ValueError(("Stale",label))
    log=logs.read_text(encoding="utf-8-sig")
    c.playback(log,"Sun")
    if log.count(COVER)!=2:raise ValueError("Plants")
    frames=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if (list(map(int,frames))!=[t*30-1 for t,_,_ in POSES.values()]
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(POSES)
        or log.count("taken with size: 1920 x 1080")!=len(POSES)):raise ValueError("Frame order")
    doc=locations(read(MAP),read(SCENE),log)
    views={}
    info=[]
    for i,k in enumerate(POSES,1):
        path=d/f"Sun_{i:02}_{k}.png"
        raw=d/(k+".json")
        if not (d/"plan.sha256").stat().st_mtime_ns<raw.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError(("Stale aerial",k))
        c.valid(path,(1920,1080))
        spec=projection(k,read(raw))
        if spec:info.append(spec)
        views[k]=path
        files[k+".png"]=path
        files[k+".json"]=raw
    if info[0]["id"]!="whole" or min(info[0]["w"],info[0]["h"])<1024:raise ValueError("Map cropped")
    files.update(map=MAP,scenario=SCENE,log=logs)
    return doc,info,views,{key:digest(p) for key,p in files.items()}


def install(doc,image):
    geography,info,views,sources=survey()
    if read(RECORD)!=sources:raise ValueError("Stale Battle map")
    doc.update(geography)
    doc["aerial"]=[dict(**row,src=image(views[row["id"]])) for row in sorted(info,key=lambda r:r["h"])]
    item,=[r for r in doc["review"]["village"] if r["name"]=="Full landscape"]
    item.update(source="Private Battle · Brodek",
        note="The full playable square, then the farm, village, ridge and both crossings. Open Map to zoom and switch between the ground plan and Battle.",
        views={name:image(views[key]) for name,key in {"Overhead":"whole","Valley":"horizon","Village":"village",
            "Farm":"farm","Ridge":"ridge","South":"south","North":"north"}.items()})


if __name__=="__main__":
    verify()
    geography,info,views,sources=survey()
    print(len(views),"views",len(geography["footprints"]),"buildings",geography["trialBuildings"],"authored")
    RECORD.write_text(json.dumps(sources,indent=1))
    refresh_review(SITE,install)
