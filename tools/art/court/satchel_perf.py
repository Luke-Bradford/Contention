"""Scoped and paired foreground appearance timing. One frame counter wraps every 1000 frames."""
import json,re,statistics
from datetime import datetime
from sky_perf import MARK
from satchel_project import HERE,WORK,TRIAL,REPORT,digest,read,verify
from satchel_check import STILLS,check_log,CMD,early_camera,cameras,signature,old
from wardrobe_check import LOOK,PACKS,SCENARIO,counts

ROOT=WORK/"Timing"
ORDER={"Out":(0,1,1,0),"Back":(1,0,0,1)}


def elapsed(rows,first):
    if len(rows)!=4 or [int(f) for _,f,_ in rows]!=[(first+j*60)%1000 for j in range(4)]:
        raise ValueError(("Check fixed steps",first,rows))
    times=[datetime.strptime(t,"%Y.%m.%d-%H.%M.%S:%f") for t,_,_ in rows]
    intervals=[(b-a).total_seconds() for a,b in zip(times,times[1:])]
    if min(intervals)<=0:raise ValueError("Clock change")
    return round(sum(intervals)*1000/180,3)


def roster(section,enabled):
    if SCENARIO not in section or "not imported (plain)" in section:raise ValueError("Unexpected roster")
    found=re.findall(LOOK,section)
    if len(found)!=1:raise ValueError(("Rebuild",found))
    n,new,stamp,line=found[0]
    row=dict(count=int(n),fingerprint=stamp,kits=counts(line))
    if row!=read(old.PICK)["roster"] or n!=new:raise ValueError("Reassignment")
    expected={f"/Game/Units/Kits/SM_{k}.SM_{k}" for k in PACKS}
    actual=re.findall(r"Battle view: kit model (\S+) loaded",section)
    if set(actual)!=(expected if enabled else set()):raise ValueError(("Check imports",enabled,actual))


def measure(tag):
    folder=ROOT/tag
    for k,p in dict(script=HERE/"satchel_perf.ps1",views=HERE/"wardrobe_views.json",sky=HERE/"daylight.json",
                    inputs=REPORT,runtime=TRIAL/"Binaries/Win64/UnrealEditor-Contention.dll").items():
        if signature(ROOT,tag,k)!=digest(p):raise ValueError("Stale "+k)
    path=folder/(tag+".log")
    check_log(path,"Battle view done:")
    log=path.read_text(encoding="utf-8-sig")
    if (json.loads((folder/"result.json").read_text(encoding="utf-8-sig"))["ExitCode"] or
        "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I) or
        "usage: Contention." in log or any(f not in log for f in ("-NoTextureStreaming","-UseFixedTimeStep","-FPS=30"))):
        raise ValueError("Check timing setup")
    sky=read(HERE/"daylight.json")
    parts=re.split(CMD+r"SoldierLooks ([01])\r?\n",log)
    if tuple(map(int,parts[1::2]))!=ORDER[tag]:raise ValueError("Check appearance order")
    results=[]
    for i,(stage,enabled) in enumerate(zip(parts[2::2],ORDER[tag],strict=True)):
        if len(re.findall(CMD+r"Battle greybox_01 slice",stage))!=1:raise ValueError("Missing rebuild")
        roster(stage,enabled)
        if re.findall(CMD+r"LightRig ([^\r\n]+)",stage)!=[sky["cloud"]+" "+sky["Village"]["cloud"]]:
            raise ValueError("Illumination")
        if re.findall(CMD+r"SoldierTint (\d)",stage)!=["0"]:raise ValueError("Team display")
        points=MARK.findall(stage)
        if len(points)!=8:raise ValueError("Missing checkpoint")
        row=dict(live=enabled)
        for offset,h in enumerate((40,90)):
            key=f"edp{h}"
            previous=read(STILLS/"Cloud/Mend"/(key+".json"))
            group=points[offset*4:offset*4+4]
            for j,(_,_,name) in enumerate(group):
                if name!=f"{key}_{i}_{j}":raise ValueError(name)
                early_camera(key,read(folder/(name+".json")),previous,cameras("Cloud"))
            row[key]=elapsed(group,299+i*720+offset*270)
        results.append(row)
    print(tag,results)
    return dict(log=digest(path),runs=results)


def compare(samples):
    report={}
    for k in ("edp40","edp90"):
        times={mode:[s[k] for rows in samples.values() for s in rows["runs"] if s["live"]==mode] for mode in (0,1)}
        if any(len(v)!=4 for v in times.values()):raise ValueError("Unbalanced comparison")
        off,on=[statistics.median(times[i]) for i in (0,1)]
        pairs=[]
        for job in samples.values():
            for i in (0,2):
                a,b=sorted(job["runs"][i:i+2],key=lambda x:x["live"])
                if a["live"]!=0 or b["live"]!=1:raise ValueError("Unmatched interval")
                pairs.append(round(b[k]-a[k],3))
        report[k]=dict(uniform=round(off,3),personal=round(on,3),pairedDeltas=pairs)
    return report


if __name__=="__main__":
    import sys
    verify()
    results={t:measure(t) for t in (sys.argv[1:] or ORDER)}
    if set(results)==set(ORDER):
        stats=compare(results)
        print(stats)
        (ROOT/"timing.json").write_text(json.dumps(dict(samples=results,summary=stats),indent=1))
