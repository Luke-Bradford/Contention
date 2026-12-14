"""Match the two road crossings to the actual game step, map, roster, camera and material."""
import json,math,re
import numpy as np
from crossing_project import ROOT,WORK,HERE,TRIAL,REPORT,MAP,kits,digest,read,verify
from satchel_check import signature,assignment,BAD,SCENARIO,CMD,check_log,old
from twill_check import compare,photo
from gallery import valid

PLAN=HERE/"crossing_views.json"
VIEWS=read(PLAN)
REVIEW=ROOT/"review.json"
SERIES={"Base":("Cloud","Sun"),"Tar":("Cloud","Sun","Tint")}
PAIRS={"Boots":("heel","path"),"Field":("adc40","edp40"),"Wide":("adc90","edp90")}


def camera(key,data,sky,reference=None):
    _,height,pose=VIEWS[key]
    specs=[float(v) for v in pose.split()]
    ev,light=(12.2,"lowsun") if sky=="Sun" else (11.86,"overcast")
    if (data["output_size"]!=[1920,1080] or data["scalability_level"]!=2 or data["screen_percentage"]!=100
        or data["dynamic_resolution_mode"]!=0 or data["light_preset"]!=light or abs(data["ev100"]-ev)>.005
        or data["height_above_ground_m"]<.5 or data["frozen"]!=bool(not height)):
        raise ValueError(("Check camera",key,data))
    if height:
        x,y,yaw=specs
        pitch={40:-42.177795,90:-50}[height]
        back=height/math.tan(math.radians(-pitch))
        if abs(data["height_above_ground_m"]-height)>1.5:raise ValueError(key)
        specs=[x-back*math.cos(math.radians(yaw)),y+back*math.sin(math.radians(yaw)),data["eye_z_m"],pitch,yaw,50]
    def values(a):return [*a["eye_sim_m"],a["eye_z_m"],a["pitch_deg"],a["yaw_deg"],a["fov_h_deg"],a["roll_deg"]]
    np.testing.assert_allclose(values(data),[*specs,0],rtol=0,atol=.004)
    if reference is not None:
        np.testing.assert_allclose(values(data),values(reference),rtol=0,atol=.002)


def playback(log,sky):
    if (re.search(BAD,log) or SCENARIO not in log or "Battle view done:" not in log or
        "usage: Contention." in log or "LogExit: Exiting." not in log or
        any(v not in log for v in ("-NoTextureStreaming","-UseFixedTimeStep","-FPS=30"))):
        raise ValueError("Capture conditions")
    if assignment(log,"Personal")!=read(old.PICK)["roster"]:raise ValueError("Clothing or people differ")
    day=read(HERE/"daylight.json")
    k="sun" if sky=="Sun" else "cloud"
    if re.findall(CMD+r"LightRig ([^\r\n]+)",log)!=["overcast",day[k]+" "+day["Village"][k]]:raise ValueError("Sky")
    if re.findall(CMD+r"SoldierTint (\d)",log)!=[str(int(sky=="Tint"))]:raise ValueError("Colour overlay")
    if re.findall(r"Selection: squads (\[.*?\])",log)!=["[1]","[]"]:raise ValueError("Selection")
    if re.findall(r"Orders: move squads [^\r\n]+",log)!=["Orders: move squads [1] to (542.0, 60.0) m at normal pace on tick 72"]:
        raise ValueError("Movement order")
    if "Battle tick 1200 hash f4dcdd4d6402e4d6" not in log:raise ValueError("Different simulation")


def checked(folder,label,mode,sky,script):
    project=WORK if mode=="Tar" else kits.ROOT
    trial=project/"Trial"
    for name,path in dict(inputs=project/"bindings.json",plan=PLAN,sky=HERE/"daylight.json",script=HERE/script,
                          runtime=trial/"Binaries/Win64/UnrealEditor-Contention.dll").items():
        if signature(folder,label,name)!=digest(path):raise ValueError(("Stale run",label,name))
    body=(folder/label/(label+".log")).read_text(encoding="utf-8-sig")
    playback(body,sky)
    return body


def series(mode,sky,base=None):
    folder=ROOT/"Views"/mode
    d=folder/sky
    log=checked(folder,sky,mode,sky,"crossing.ps1")
    stamps=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if (list(map(int,stamps))!=[round(t*30)-1 for t,_,_ in VIEWS.values()]
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(VIEWS)
        or log.count("taken with size: 1920 x 1080")!=len(VIEWS)):raise ValueError("Frame order")
    frames={}
    for i,key in enumerate(VIEWS,1):
        png=d/f"{sky}_{i:02}_{key}.png"
        raw=d/(key+".json")
        if not (d/"plan.sha256").stat().st_mtime_ns<raw.stat().st_mtime_ns<=png.stat().st_mtime_ns:
            raise ValueError("Old image "+key)
        valid(png,(1920,1080))
        info=read(raw)
        camera(key,info,sky,base[key][1] if base else None)
        frames[key]=(png,info)
    return frames


def sources(full=False):
    verify(full=full)
    check_log(WORK/"Import.log","Verified the two crossing surfaces")
    if "refresh" in read(REPORT):
        if read(REPORT)["refresh"]!=digest(HERE/"crossing_refresh.py"):raise ValueError("Recheck refresh")
        check_log(WORK/"Refresh.log","Verified the refreshed road mask")
    groups={}
    for mode,skies in SERIES.items():
        for sky in skies:
            ref=groups.get(("Tar","Cloud") if sky=="Tint" else ("Base",sky))
            groups[mode,sky]=series(mode,sky,ref)
    return groups


def manifest(groups):
    result={}
    for (mode,sky),frames in groups.items():
        folder=ROOT/"Views"/mode/sky
        result[mode+sky]=dict(log=digest(folder/(sky+".log")),
            frames={k:[digest(p),digest(folder/(k+".json"))] for k,(p,_) in frames.items()})
    return dict(scenes=result,material=digest(REPORT),processor=digest(HERE/"crossing_check.py"))


def changes(groups,sky):
    a=groups["Tar","Cloud"] if sky=="Tint" else groups["Base",sky]
    b=groups["Tar",sky]
    return {key:compare(photo(a[key]),photo(b[key])) for key in VIEWS}


def review():
    groups=sources()
    if read(REVIEW)["source"]!=manifest(groups):raise ValueError("Review the current crossing stills")
    return groups


def off_road(a,b,key):
    y,x=np.ogrid[:1080,:1920]
    beyond=abs(x-960)>410 if key.startswith("adc") else abs(y-540)>294
    mask=np.broadcast_to(beyond,(1080,1920))
    return compare(photo(a[key]),photo(b[key]),mask)["over22"]


# Same soldier in both pictures. These pixel centres belong to this camera plan.
FOCUS={"adc40":(769,532),"edp40":(823,498),"adc90":(818,543),"edp90":(960,574)}


def team_sample(key,a,b):
    x,y=FOCUS[key]
    r=36 if key.endswith("40") else 18
    cut=np.s_[y-r:y+r,x-r:x+r]
    delta=b[cut].astype(np.int16)-a[cut].astype(np.int16)
    shift=(delta[:,:,0]-delta[:,:,2])*(1 if key.startswith("edp") else -1)
    shifted=shift[shift>11]
    if shifted.size<95:raise ValueError("Check team colour on "+key)
    return dict(changed=int(shifted.size),median=float(np.median(shifted)))


def capture():
    groups=sources(full=True)
    stats={sky:changes(groups,sky) for sky in SERIES["Tar"]}
    edges={sky:{k:off_road(groups["Base",sky],groups["Tar",sky],k)
                for k,(_,height,_) in VIEWS.items() if height} for sky in SERIES["Base"]}
    teams={k:team_sample(k,photo(groups["Tar","Cloud"][k]),photo(groups["Tar","Tint"][k])) for k in FOCUS}
    print(teams)
    for sky,items in stats.items():
        print(sky,{k:v["over22"] for k,v in items.items()},edges.get(sky,{}))
        if sky=="Tint":continue
        if items["control"]["over22"]>900:raise ValueError("Check off-road camera")
        for k,row in items.items():
            if k!="control" and row["over22"]<15000:raise ValueError(("Surface missing",sky,k))
            if k in edges[sky] and edges[sky][k]>.02*row["over22"]:raise ValueError(("Check road width",sky,k))
    REVIEW.write_text(json.dumps(dict(source=manifest(groups),pixels=stats,edges=edges,overlay=teams),indent=1))


if __name__=="__main__":capture()
