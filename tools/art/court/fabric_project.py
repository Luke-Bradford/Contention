"""Independent private Battle levels. Never change the skeletal mesh or the shared game."""
import argparse
from frontage_project import TRIAL as BASE,FIELD,HERE,LEVEL,read,digest,independent,verify as frontage
from kit_project import ASSET,COPY as KIT,WORK as SOURCE
from verge_project import copy_files,check_files

WORK=FIELD/"Fabric"
DEST="Content/Bench/Field/Fabric"
CLOTH="Content/Bench/Field/Kit/M_ADCWornCloth.uasset"
MODES=("Control","Dyed","Repeat")
CHANGE={LEVEL,CLOTH}


def check(mode,create=False,full=False,editing=False):
    if mode not in MODES:
        raise ValueError(mode)
    root=WORK/mode
    trial=root/"Trial"
    frontage()
    for k in (ASSET,CLOTH):
        if digest(KIT/k)!=digest(BASE/k):
            raise ValueError("Review original clothing "+k)
    if create:
        copy_files(BASE,root,CHANGE)
    check_files(BASE,root,CHANGE,DEST,full)
    if digest(trial/ASSET)!=digest(BASE/ASSET):
        raise ValueError("Unexpected skeletal mesh change")
    if create:
        return
    previous=root/"record.json"
    if previous.exists():
        record=read(previous)
        if record["mode"]!=mode:
            raise ValueError(mode)
        if not editing:
            for file,sha in record["inputs"].items():
                if digest(HERE/file)!=sha:
                    raise ValueError("Refresh "+file)
        hashes=record["files"]
    elif editing:
        hashes={k:digest(BASE/k) for k in CHANGE}
    else:
        raise ValueError("Missing record")
    paths=CHANGE|{p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    if (paths!=set(hashes) or any(digest(independent(trial/k,trial))!=sha for k,sha in hashes.items())):
        raise ValueError("Unexpected package change")
    if not editing:
        if ((digest(trial/CLOTH)==digest(BASE/CLOTH))!=(mode=="Control")
            or digest(trial/LEVEL)==digest(BASE/LEVEL) or record["model"]!=read(SOURCE/"bindings.json")):
            raise ValueError("Check material or model")
    print("PASS private "+mode+" and unchanged character")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for key in ("editing","copy","full"):
        p.add_argument("--"+key,action="store_true")
    args=p.parse_args()
    check(args.mode,args.copy,args.full,args.editing)
