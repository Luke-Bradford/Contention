"""Compare the two private Battle runs at matched transforms and light."""
import json,re
from math import sin,cos,tan,radians
from PIL import Image
import numpy as np
from fleet_project import HERE,WORK,MODES,BUILD,read,digest,verify
from fleet_livery import PARK,IDS,roster
from stride_check import staged,CORE,SCENARIO

VIEWS=read(HERE/"fleet_views.json")
NEAR={"Shop":"group","Street":"street","Roofs":"roof","Green":"sage","Rolls":"rolls",
      "Cover":"tarpaulin","Low sun":"groupSun"}
DISTANCE={"40 m":"game40","90 m":"game90","40 m · Sun":"game40Sun","90 m · Sun":"game90Sun"}
TITLES=("Three transports","Three at 40 and 90 m")


def camera(key,cam,views=VIEWS):
    sun=key.endswith("Sun")
    game=key.startswith("game")
    if (cam["output_size"]!=[1920,1080] or cam["screen_percentage"]!=100 or
        cam["dynamic_resolution_mode"] or cam["scalability_level"]!=2 or cam["fov_axis"]!="horizontal" or
        cam["light_preset"]!=("lowsun" if sun else "overcast") or cam["frozen"]==game or
        abs(cam["ev100"]-(12.2 if sun else 11.86))>.0001 or abs(cam["roll_deg"])>.0001):
        raise ValueError("Render settings "+key)
    target=list(map(float,views[key].split()))
    h=cam["height_above_ground_m"]
    pitch,yaw,fov=(cam[k] for k in ("pitch_deg","yaw_deg","fov_h_deg"))
    x,y=cam["eye_sim_m"]
    if game:
        height=int(re.match(r"game([0-9]+)",key)[1])
        if height==150:
            # Eye altitude is reported relative to the verge beneath the
            # camera, while CameraLook aims at the shop forecourt at z=.10.
            if abs(h-149.60811)>.002:
                raise ValueError("Check camera ground at 150 m")
            h=cam["eye_z_m"]-.10
        length=h/tan(radians(-pitch))
        target.extend((height,{40:-42.1778,90:-50.,150:-52.78174}[height],50.))
        actual=[x+length*cos(radians(yaw)),y-length*sin(radians(yaw)),yaw,h,pitch,fov]
    else:
        actual=[x,y,cam["eye_z_m"],pitch,yaw,fov]
    if max(abs(a-b) for a,b in zip(actual,target,strict=True))>.002:
        raise ValueError((key,actual,target))


def same_camera(a,b):
    # Unreal rounds ground-relative altitude slightly differently across runs.
    # Allow at most one micrometre vertically, no drift along other axes.
    vertical={"eye_world_cm","eye_z_m","height_above_ground_m"}
    return (a.keys()==b.keys() and all(a[k]==b[k] for k in a.keys()-vertical)
            and a["eye_world_cm"][:2]==b["eye_world_cm"][:2]
            and abs(a["eye_world_cm"][2]-b["eye_world_cm"][2])<=.0001
            and all(abs(a[k]-b[k])<=.000001 for k in ("eye_z_m","height_above_ground_m")))


def placement(rows,mode):
    looks=roster()
    for r,key,pose in zip(rows,IDS,PARK,strict=True):
        k=key if mode=="Individual" else IDS[1]
        load=looks[k]["load"]
        if (r["pose"]!=list(pose) or r["id"]!=key or r["look"]!=looks[k] or
            not r["model"].endswith(".SM_FleetCab") or not r["paint"].endswith(".MI_Transport_"+k) or
            bool(r["extra"])!=(load!="bare") or bool(r["cargo"])!=bool(r["extra"]) or
            r["extra"] and not r["cargo"].endswith(".SM_Fleet_"+load)):
            raise ValueError("Check staged cab "+key)


def capture(mode,valid,full=False):
    verify(mode,full=full)
    home=WORK/mode
    root=WORK/"Shots"
    folder=root/mode
    report=home/"fit.json"
    recipe=HERE/"fleet_views.json"
    for k,path in (("report",report),("script",HERE/"fleet.ps1"),("runtime",home/"Trial"/CORE[3]),("views",recipe)):
        if staged.signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    placement(read(report)["actors"],mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    if (re.search(staged.ISSUES,imp) or "Verified private Fleet "+mode not in imp or
        re.search(staged.ISSUES,logs) or SCENARIO not in logs or "LogExit: Exiting." not in logs or
        "Battle view done:" not in logs or logs.count("taken with size: 1920 x 1080")!=len(VIEWS) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(VIEWS)):
        raise ValueError("Inspect "+str(folder))
    files={}
    for i,key in enumerate(VIEWS,1):
        path=folder/f"{mode}_{i:02}_{key}.png"
        meta=folder/(key+".json")
        valid(path,(1920,1080))
        if not path.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=report.stat().st_mtime_ns:
            raise ValueError("Stale "+str(path))
        cam=read(meta)
        camera(key,cam)
        files[key]=(path,cam)
    return files


def project(cam,pose):
    x,y,z,_=pose
    dx,dy,dz=(.01*(v-w) for v,w in zip((x,y,z+144),cam["eye_world_cm"]))
    angle=radians(cam["yaw_deg"])
    pitch=radians(cam["pitch_deg"])
    d=cos(angle)*dx+sin(angle)*dy
    focal=960/tan(radians(cam["fov_h_deg"]/2))
    scale=focal/(cos(pitch)*d+sin(pitch)*dz)
    return (960+scale*(cos(angle)*dy-sin(angle)*dx),540-scale*(cos(pitch)*dz-sin(pitch)*d),scale)


def difference(one,two):
    def pixels(path):
        with Image.open(path) as im:
            return np.asarray(im,dtype=np.int16)[:,:,:3]
    return np.max(abs(pixels(one)-pixels(two)),axis=2)>22


def counts(frame,cam,radius):
    values=[]
    for pose in PARK:
        x,y,scale=project(cam,pose)
        r=round(radius*scale)
        i,j=round(x),round(y)
        if i<r or j<r or i+r>=1920 or j+r>=1080:
            raise ValueError("Transport out of view")
        values.append(int(frame[j-r:j+r,i-r:i+r].sum()))
    return values


def check_samples(result):
    # The unchanged centre and the repeat pass give a local noise estimate.
    # Reject invisible variations and changes shared across the whole row.
    repeat=max(max(result[k]) for k in MODES)
    for key in ("group","groupSun",*DISTANCE.values()):
        left,centre,right=result[key]
        if min(left,right)<=10*max(centre,repeat,1):
            raise ValueError("Check the two outer cabs against the centre in "+key)


def records(valid,full=False):
    control,changed=(capture(m,valid,full) for m in MODES)
    rows={}
    for k,(a,cam) in control.items():
        b,actual=changed[k]
        if not same_camera(cam,actual):
            raise ValueError("Different cameras "+k)
        rows[k]=[digest(a),digest(b)]
    result={}
    for k in ("group","groupSun",*DISTANCE.values()):
        before,cam=control[k]
        after=changed[k][0]
        result[k]=counts(difference(before,after),cam,.83)
    for name,group in zip(MODES,(control,changed)):
        result[name]=counts(difference(group["group"][0],group["returnView"][0]),group["group"][1],.83)
    print("Changed pixels in parked order",result)
    check_samples(result)
    signature=dict(images=rows,differences=result)
    file=WORK/"review.json"
    if full:
        file.write_text(json.dumps(signature,indent=1))
    elif signature!=read(file):
        raise ValueError("Check new capture first")
    return control,changed


def cards(valid,image):
    control,changed=records(valid)
    def row(i,views,note):
        def pack(s):return {name:image(s[k][0]) for name,k in views.items()}
        return dict(name=TITLES[i],source="Private Battle · parked ADC models",note=note,
                    views=pack(changed),installed=pack(control),primary="Varied",baseline="Identical")
    return [row(0,NEAR,"One cab, three finishes. Compare the roofs and bonnets. The middle transport stays the same. These are parked examples with saved IDs."),
            row(1,DISTANCE,"Look outside the village shop. The roof loads and broad paint tones carry further than the dirt. Check both skies.")]


def install(doc,items):
    units=doc["review"]["units"]
    names=[r["name"] for r in units]
    i=names.index("Light transport")
    previous=[r for r in names if r in TITLES]
    if ([r["name"] for r in items]!=list(TITLES) or
        previous and (previous!=list(TITLES) or names[i-len(previous):i]!=previous)):
        raise ValueError("Check vehicle grouping")
    units[i-len(previous):i]=items


if __name__=="__main__":
    import sys
    from gallery import SITE,refresh_review,valid
    if sys.argv[1:]==["--publish"]:
        if (WORK.parent/"Nose/review.json").is_file():
            from nose_check import publish
            publish()
        else:
            refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image)))
    elif len(sys.argv)==1:
        records(valid,True)
    else:
        raise SystemExit("Run with no option to audit, then --publish")
