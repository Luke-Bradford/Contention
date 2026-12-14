"""Require live Battle assignment, kit imports, matching views and a fresh launch."""
import argparse,json,re
from wardrobe_project import (WORK,TRIAL,HERE,PACKS,RUNS,read,digest,verify)
from sleeve_check import early_camera
from field_check import signature
from patina_check import SCENARIO,BAD,photo
from wash_check import compare

STILLS=WORK/"Focus"
EARLY=read(HERE/"wardrobe_views.json")
LOOK=r"Battle view: looks (\d+) \((\d+) new\), fingerprint ([0-9a-f]{16}), kits ([^\r\n]+)"
CMD=r"-ContentionAt [\d.]+ s: Contention\."


def counts(text):
    parts=re.fullmatch(r"adc: ((?:\w+ \d+ ?)+) edp: ((?:\w+ \d+ ?)+)",text)
    if not parts:raise ValueError("Check kit roster "+text)
    result={}
    for faction,items in zip(("adc","edp"),parts.groups(),strict=True):
        pairs=re.findall(r"(\w+) (\d+)",items)
        row={k:int(n) for k,n in pairs}
        expected={"plain"}|{p[4:] for p in PACKS if p.startswith(faction+"_")}
        if set(row)!=expected or len(row)!=len(pairs) or min(row.values())<1 or max(row.values())-min(row.values())>1:
            raise ValueError(("Check distribution",faction,row))
        result[faction]=row
    return result


def assignment(log,mode):
    if mode not in RUNS:raise ValueError(mode)
    value="0" if mode=="Uniform" else "1"
    if re.findall(CMD+r"SoldierLooks (\d)",log)!=[value]:raise ValueError("Check look switch")
    pieces=re.split(CMD+r"Battle greybox_01 slice\r?\n",log)
    if len(pieces)!=2 or not re.search(CMD+"SoldierLooks "+value,pieces[0]):raise ValueError("Rebuild required")
    expected={f"/Game/Units/Kits/SM_{k}.SM_{k}" for k in PACKS}
    casts=[]
    for i,part in enumerate(pieces):
        if SCENARIO not in part:raise ValueError("Check slice data")
        found=re.findall(LOOK,part)
        if not found:raise ValueError("Missing appearance assignment")
        size,added,fingerprint,line=found[0]
        kits=counts(line)
        if int(size)!=sum(sum(r.values()) for r in kits.values()) or size!=added:raise ValueError("Roster size")
        casts.append(dict(count=int(size),fingerprint=fingerprint,kits=kits))
        paths=re.findall(r"Battle view: kit model (\S+) loaded",part)
        if "not imported (plain)" in part or set(paths)!=(set() if i and value=="0" else expected):
            raise ValueError(("Recheck runtime kit selection",i,paths))
    if casts[0]!=casts[1]:raise ValueError("Changed roster on restart")
    return casts[0]


def frames(mode,valid):
    root=STILLS/mode
    receipt=WORK/"bindings.json"
    for key,path in (("script",HERE/"wardrobe.ps1"),("views",HERE/"wardrobe_views.json"),
                     ("sky",HERE/"daylight.json"),("report",receipt),
                     ("runtime",TRIAL/"Binaries/Win64/UnrealEditor-Contention.dll")):
        if signature(STILLS,mode,key)!=digest(path):raise ValueError(("Stale captures",mode,key))
    log=(root/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "usage: Contention." in log or "Battle view done:" not in log or
        "-UseFixedTimeStep" not in log or "-FPS=30" not in log or "LogExit: Exiting." not in log or
        log.count("taken with size: 1920 x 1080")!=len(EARLY)):raise ValueError("Check private Battle "+mode)
    if re.findall(CMD+r"SoldierTint (\d)",log)!=["0"]+["1" if k.endswith("Tint") else "0" for k in EARLY]:
        raise ValueError("Check team tint")
    roster=assignment(log,mode)
    files={}
    for i,key in enumerate(EARLY,1):
        path=root/f"{mode}_{i:02}_{key}.png"
        pose=root/(key+".json")
        if not receipt.stat().st_mtime_ns<pose.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError("Stale "+key)
        valid(path,(1920,1080))
        files[key]=(path,read(pose))
    return roster,files


def inspect(result):
    if set(result["on"])!=set(EARLY) or set(result["repeat"])!=set(EARLY):raise ValueError("Missing comparison")
    for k in EARLY:
        first=result["on"][k]["over22"]
        again=result["repeat"][k]["over22"]
        if first<max(3,again*2):raise ValueError(("Inspect differences",k,first,again))


def review(valid,full=False,save=False):
    verify(full=full)
    log=(WORK/"Import.log").read_text(encoding="utf-8-sig")
    if "Verified four personal packs and two cloth parents" not in log or re.search(BAD,log):
        raise ValueError("Recheck pack import")
    cohorts={}
    groups={}
    for mode in RUNS:
        cohorts[mode],groups[mode]=frames(mode,valid)
    if any(v!=cohorts["Personal"] for v in cohorts.values()):raise ValueError("Changing roster")
    for k in EARLY:
        for m in RUNS:early_camera(k,groups[m][k][1],groups["Personal"][k][1],EARLY)
    record=dict(bindings=digest(WORK/"bindings.json"),roster=cohorts["Personal"],
                images={m:{k:digest(v[0]) for k,v in group.items()} for m,group in groups.items()})
    file=WORK/"review.json"
    if save:
        result=dict(record=record,on={},repeat={})
        for k in EARLY:
            actual=photo(groups["Personal"][k])
            result["on"][k]=compare(actual,photo(groups["Uniform"][k]))
            result["repeat"][k]=compare(actual,photo(groups["Repeat"][k]))
        print(record["roster"])
        print({k:(result["on"][k]["over22"],result["repeat"][k]["over22"]) for k in EARLY})
        inspect(result)
        file.write_text(json.dumps(result,indent=1))
    else:
        result=read(file)
        if result["record"]!=record:raise ValueError("Check infantry records")
        inspect(result)
    return groups


if __name__=="__main__":
    from gallery import valid
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true")
    review(valid,p.parse_args().full,True)
