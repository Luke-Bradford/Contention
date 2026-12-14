"""The farm on the private tractor level, with the same running game, map and dressing data."""
from pathlib import Path
import argparse
from tractor_project import (HERE,FIELD,TRIAL as BASE,LEVEL,MAP,DRESSING,FOLDER,ASSET as TRACTOR,
                             FILES as TRAILERS,read,digest,independent,copy_files,check_files,
                             verify as source_verify)

WORK=FIELD/"Apron"
CONTROL=WORK/"Reference"
REFERENCE=CONTROL/"Trial"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/Apron"
BARN="Content/Environment/Buildings/Meshes/SM_farm_barn.uasset"
TYRE="SM_tyre_0"
SPARE=FOLDER+"/"+TYRE+".uasset"
GROUND="SM_Court_FarmApron"
KEYS={LEVEL,SPARE}


def verify(create=False,importing=False,full=False):
    source_verify()
    if create and not (WORK/"copy.json").exists():
        copy_files(BASE,WORK,KEYS)
    if create and not (CONTROL/"copy.json").exists():
        copy_files(BASE,CONTROL,set())
    check_files(BASE,CONTROL,set(),DEST,full)
    check_files(BASE,WORK,KEYS,DEST,full)
    if (CONTROL/"runtime.json").exists() and read(CONTROL/"runtime.json")!=read(WORK/"runtime.json"):
        raise ValueError("Match control and revised runtimes")
    if any(digest(BASE/p)!=digest(TRIAL/p) for p in (MAP,DRESSING,BARN,TRACTOR,*TRAILERS)):
        raise ValueError("Surveyed assets changed")
    if create or importing:
        return
    data=read(WORK/"packages.json")
    if (any(digest(BASE/p)==digest(TRIAL/p) for p in KEYS)
        or set(data["files"])!=KEYS|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}):
        raise ValueError("Missing farm assets")
    for filename,sha in data["sources"].items():
        if digest(Path(filename))!=sha:
            raise ValueError("Rebuild "+filename)
    for rel,sha in data["files"].items():
        if digest(independent(TRIAL/rel,TRIAL))!=sha:
            raise ValueError("Changed "+rel)
    print("PASS isolated farm level")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for flag in ("copy","importing","full"):
        parser.add_argument("--"+flag,action="store_true")
    opts=parser.parse_args()
    verify(opts.copy,opts.importing,opts.full)
