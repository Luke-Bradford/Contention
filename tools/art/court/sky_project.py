"""Independent copies of the Daylight tram level and its dependencies."""
import argparse
import json
import shutil
from pathlib import Path
from day_project import COPY as SOURCE, WORK as DAY, CORE, HERE, LEVEL, SKY, read, digest, independent

WORK=DAY.parent/"Skyline"
COPY=WORK/"Trial"
BUILD=WORK/"Build"
INDEX=WORK/"originals.json"
DEST="Content/Bench/Court/Skyline"
MODES=("Control","Blocks")


def copy():
    if INDEX.exists():
        raise ValueError("Keep the existing street")
    independent(COPY,WORK).mkdir(parents=True,exist_ok=True)
    src=read(DAY/"sources.json")
    scene=read(DAY/"street.json")
    records={}
    for key in (*src["files"],SKY):
        if key.startswith("Content/") and not key.startswith(("Content/Bench/","Content/Environment/Street/",
                "Content/Lighting/","Content/Units/","Content/Characters/","Content/Vfx/","Content/Weapons/")) and key!=LEVEL:
            continue
        old=independent(SOURCE/key,SOURCE)
        new=independent(COPY/key,COPY)
        expected=scene["map"] if key==LEVEL else scene["sky"] if key==SKY else src["files"][key][0]
        if not new.exists():
            new.parent.mkdir(exist_ok=True,parents=True)
            with new.open("xb") as dst,old.open("rb") as inp:
                shutil.copyfileobj(inp,dst,1024*1024)
        if digest(new)!=expected:
            raise ValueError("Incomplete copy "+key)
        records[key]=[expected,new.stat().st_mtime_ns]
    independent(INDEX,WORK).write_text(json.dumps(dict(files=records,runtime=src["runtime"],
        street=digest(DAY/"street.json")),indent=1))


def check(full=False):
    doc=read(INDEX)
    if digest(DAY/"street.json")!=doc["street"] or digest(SOURCE/LEVEL)!=doc["files"][LEVEL][0]:
        raise ValueError("Recheck Daylight source")
    for key,(sha,stamp) in doc["files"].items():
        p=independent(COPY/key,COPY)
        if key==LEVEL:
            if digest(p)!=sha and digest(p)!=read(WORK/"Blocks/report.json")["map"]:
                raise ValueError("Unrecorded map change")
        elif p.stat().st_mtime_ns!=stamp or (full or key in (*CORE,SKY)) and digest(p)!=sha:
            raise ValueError("Source changed "+key)
    for f in (COPY/"Content").rglob("*"):
        if f.is_file() and independent(f,COPY).relative_to(COPY).as_posix() not in doc["files"] and not f.is_relative_to(COPY/DEST):
            raise ValueError(f)
    print("PASS",len(doc["files"]),"isolated inputs",doc["runtime"]["build"])


def stage(mode):
    independent(WORK/mode,WORK).mkdir(exist_ok=True)
    if mode=="Blocks":
        for key,sha in read(BUILD/"verified.json").items():
            if digest(Path(key))!=sha:
                raise ValueError("Rebuild "+key)
    shutil.copyfile(SOURCE/LEVEL,independent(COPY/LEVEL,COPY))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    p.add_argument("--full",action="store_true")
    p.add_argument("--stage",choices=MODES)
    a=p.parse_args()
    if a.copy:
        copy()
    check(a.full)
    if a.stage:
        stage(a.stage)
