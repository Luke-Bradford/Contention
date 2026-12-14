"""Read-only comparison with the installed #861 animation packages on the same private bodies."""
from pathlib import Path
import argparse,json,shutil
from verge_project import ROOT as SHARED,check_files,copy_files
import bracken_blade as base
from bracken_blade import HERE,independent,read,digest

ROOT=base.ROOT/"Steps"
SOURCE=base.TRIAL
TRIAL=ROOT/"Trial"
RECORD=ROOT/"bindings.json"
DIR="Content/Units/Soldiers"
TAGS=[f"{team}_{i}" for team in ("adc","edp") for i in range(4)]
EXTRA={"CrouchWalk","Dive","TurnLeft","TurnRight"}
ROUTINE={"Walk","Run","Idle","Kneel","KneelHit","KneelFire","Prone","ProneFire","ProneHit",
          "Crawl","Death0","Death1","Death2","Death3","Death4","Hit","Fire"}


def packages(tags,clips):
    return {f"{DIR}/Anims_{t}/A_{c}.uasset" for t in tags for c in clips}


def installed(source=SOURCE,shared=SHARED):
    data={}
    for t in TAGS:
        skeleton=f"{DIR}/SK_Soldier_{t}_Skeleton.uasset"
        if digest(shared/skeleton)!=digest(source/skeleton):raise ValueError("Skeleton mismatch "+t)
        for project,expected in ((source,ROUTINE),(shared,ROUTINE|EXTRA)):
            entries={(p.relative_to(project)).as_posix() for p in (project/DIR/("Anims_"+t)).glob("*.uasset")}
            if entries!=packages([t],expected):raise ValueError("Check animation inventory "+t)
        for p in sorted(packages([t],ROUTINE|EXTRA)):
            data[p]=digest(shared/p)
    return data


def create():
    base.verify()
    data=installed()
    copy_files(SOURCE,ROOT,packages(TAGS,ROUTINE))
    for key,sha in data.items():
        dst=independent(TRIAL/key,TRIAL)
        if dst.exists() and digest(dst)!=digest(SOURCE/key):raise ValueError(key)
        with (SHARED/key).open("rb") as src,dst.open("wb") as target:
            shutil.copyfileobj(src,target)
        if digest(dst)!=sha:raise ValueError("Changed while copying "+key)
    note=dict(art=digest(base.REPORT),script=digest(Path(__file__)),files=data)
    independent(RECORD,ROOT).write_text(json.dumps(note,indent=1))


def verify(full=False):
    note=read(RECORD)
    if note["script"]!=digest(Path(__file__)) or note["art"]!=digest(base.REPORT):
        raise ValueError("Stale private trial")
    check_files(SOURCE,ROOT,packages(TAGS,ROUTINE),"Content/Bench/Field/Unused",full,packages(TAGS,EXTRA))
    if (TRIAL/"Content/Bench/Field/Unused").exists():raise ValueError("Unexpected art")
    if note["files"]!=installed():raise ValueError("Installed animation changed")
    for p,sha in note["files"].items():
        if digest(independent(TRIAL/p,TRIAL))!=sha:raise ValueError("Animation changed "+p)
    for key in ["Binaries/Win64/UnrealEditor-Contention.dll",*(f"{DIR}/SK_Soldier_{t}.uasset" for t in TAGS)]:
        if digest(TRIAL/key)!=digest(SOURCE/key):raise ValueError(key)
    print(len(note["files"]),"animation packages, eight unchanged rigs and art models")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--create",action="store_true")
    parser.add_argument("--full",action="store_true")
    args=parser.parse_args()
    if args.create:create()
    verify(args.full)
