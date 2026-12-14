"""Match and encode the four actual Battle takes for each infantry camera."""
import argparse,json,re
import numpy as np
import bracken_blade as project
from bracken_motion import ROOT,HERE,TRIAL,independent,digest,read,REVIEW,MOTION,video,save_movie
from bracken_check import c,PLAN,COVER,series,camera

OUT=ROOT/"Light"
RECORD=OUT/"motion.json"
CASES={"Cloud":("Cloud",False),"CloudTint":("Cloud",True),"Sun":("Sun",False),"SunTint":("Sun",True)}
FPS=video.FPS
COUNT=video.COUNT


def folder(case,study):
    return (ROOT/"Movement" if case=="Cloud" else OUT/case)/study


def contract(case):
    script="bracken_motion.ps1" if case=="Cloud" else "squad_light.ps1"
    return dict(inputs=project.REPORT,sky=HERE/"daylight.json",script=HERE/script,plan=PLAN,
                runtime=TRIAL/"Binaries/Win64/UnrealEditor-Contention.dll")


def lighting(log,case):
    sky,tint=CASES[case]
    day=read(HERE/"daylight.json")
    k=sky.lower()
    if re.findall(c.CMD+r"LightRig ([^\r\n]+)",log)!=["overcast",day[k]+" "+day["Village"][k]]:
        raise ValueError("Unexpected light rig")
    if re.findall(c.CMD+r"SoldierTint ([^\r\n]+)",log)!=[str(int(tint))]:
        raise ValueError("Unexpected team colour")


def conditions(log,case):
    if (re.search(c.BAD,log) or c.SCENARIO not in log or "usage: Contention." in log
        or any(v not in log for v in ("-NoTextureStreaming","-UseFixedTimeStep","-FPS=30",
                                       "Battle view done:","LogExit: Exiting."))):
        raise ValueError("Incomplete capture")
    lighting(log,case)
    if c.assignment(log,"Personal")!=read(c.old.PICK)["roster"]:raise ValueError("Roster changed")
    if re.findall(r"Selection: squads (\[.*?\])",log)!=["[1]","[]"]:raise ValueError("Selection")
    if re.findall(r"Orders: move squads [^\r\n]+",log)!=[
            "Orders: move squads [1] to (542.0, 60.0) m at normal pace on tick 72"]:
        raise ValueError("Movement order")
    if "Battle tick 1200 hash f4dcdd4d6402e4d6" not in log:raise ValueError("Simulation")
    if re.findall(r"Map view: ground cover ([^\r\n]+)",log)!=[COVER,COVER]:raise ValueError("Ground")
    if len(re.findall(c.CMD+r"CameraWrite ",log))!=4:raise ValueError("Camera count")


def difference(a,b):
    if a.shape!=(1080,1920,3) or a.shape!=b.shape:raise ValueError("Frame dimensions")
    return int((np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)>22).sum())


def take(case,study,reference):
    d=folder(case,study)
    for k,p in contract(case).items():
        if c.signature(d.parent,study,k)!=digest(p):raise ValueError(("Changed inputs",d,k))
    file=d/(study+".log")
    log=file.read_text(encoding="utf-8-sig")
    conditions(log,case)
    tags=read(d/"takes.json")
    video.timing(log,study,tags)
    for key,tag in tags.items():
        place=TRIAL/"Saved/Capture"/tag
        shots=[independent(place/f"frame_{i:02}.png",place) for i in range(COUNT)]
        if set(shots)!=set(place.glob("*.png")):raise ValueError("Incomplete take")
        ends=[d/(key+s+".json") for s in ("","_end")]
        for p in ends:camera(key,read(p),CASES[case][0],reference[key][1])
        if not ends[0].stat().st_mtime_ns<shots[0].stat().st_mtime_ns<shots[-1].stat().st_mtime_ns<ends[1].stat().st_mtime_ns:
            raise ValueError("Stale frames")
        a,b,mid,e,f=[c.photo((shots[i],)) for i in (0,54,60,66,119)]
        movement=min(difference(a,mid),difference(mid,f),difference(a,f))
        still=c.photo(reference[key])
        bracket=[difference(still,x) for x in (b,mid,e)]
        # The sunlit tint pass has no separate still. The closest reference is the
        # matching unmarked sun shot. Check the paired frame sequence separately.
        if movement<(10000 if study=="Boots" else 250) or bracket[1]>=min(bracket[0],bracket[2]):
            raise ValueError(("Inspect time",key,movement,bracket))
        source=dict(log=digest(file),tag=tag,camera=[digest(p) for p in ends],
                    frames=[digest(p) for p in shots],minimumChange=movement,match=bracket)
        yield key,shots,d/(key+".mp4"),source


def stamp():
    return {p.name:digest(p) for p in (MOTION,REVIEW,HERE/"squad_light.py",HERE/"squad_light.ps1",
        HERE/"crossing_motion.py",HERE/"bracken_motion.py",HERE/"bracken_check.py",HERE/"daylight.json",
        project.REPORT,PLAN,TRIAL/"Binaries/Win64/UnrealEditor-Contention.dll")}


def cameras():
    return {k:study for study,keys in c.PAIRS.items() for k in keys}


def combinations(rows):
    if set(rows)!=set(CASES) or any(set(r)!=set(cameras()) for r in rows.values()):
        raise ValueError("Require both factions at all three heights in both skies and both overlay states")
    for get in (lambda v:v["source"]["tag"],lambda v:v["video"]):
        if len({get(v) for r in rows.values() for v in r.values()})!=len(CASES)*len(cameras()):
            raise ValueError("Repeated recording")


def build(preview=False):
    project.verify()
    old=read(MOTION)
    meta=stamp()
    result={case:{} for case in CASES}
    stills={sky:series("Edge",sky) for sky in ("Cloud","Sun","Tint")}
    for case,rows in result.items():
        for study in c.PAIRS:
            if preview and not (folder(case,study)/"takes.json").is_file():continue
            ref=stills["Tint" if case=="CloudTint" else CASES[case][0]]
            for key,frames,clip,source in take(case,study,ref):
                if case=="Cloud":
                    row=old["takes"][key]
                    if row["source"]!=source or digest(clip)!=row["video"]:raise ValueError("Overcast footage")
                else:
                    sha=save_movie(meta,key,frames,clip,source)
                    row=dict(source=source,video=sha)
                rows[key]=row
                print(case,key,source["minimumChange"],source["match"],flush=True)
    if preview:return
    combinations(result)
    independent(RECORD,OUT).write_text(json.dumps(dict(stamp=meta,cases=result),indent=1))


def clips(verify_frames=False):
    report=read(RECORD)
    if report["stamp"]!=stamp():raise ValueError("Recapture changed inputs")
    rows=report["cases"]
    combinations(rows)
    result={}
    for case,items in rows.items():
        for key,item in items.items():
            study=cameras()[key]
            d=folder(case,study)
            clip=d/(key+".mp4")
            src=item["source"]
            place=TRIAL/"Saved/Capture"/src["tag"]
            files=[independent(place/f"frame_{i:02}.png",place) for i in range(COUNT)]
            if (src["tag"]!=read(d/"takes.json")[key] or src["log"]!=digest(d/(study+".log"))
                or src["camera"]!=[digest(d/(key+s+".json")) for s in ("","_end")]
                or item["video"]!=digest(clip) or src["frames"][60]!=digest(files[60])):
                raise ValueError(("Recording changed",case,key))
            if verify_frames and src["frames"]!=[digest(p) for p in files]:
                raise ValueError(("Changed source",case,key))
            result[case,key]=(files,clip,item["video"])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    build(parser.parse_args().preview)
