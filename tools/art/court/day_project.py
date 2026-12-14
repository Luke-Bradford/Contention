"""Isolate the intact village and the latest tram street with a single compatible runtime."""
import argparse
import json
from pathlib import Path
import shutil

from field_snapshot import FIELD, CORE, independent, digest
import front_project as street

HERE=Path(__file__).resolve().parent
KIT=FIELD/"Kit/Trial"
WORK=FIELD.parent/"Daylight"
COPY=WORK/"Trial"
INDEX=WORK/"sources.json"
LEVEL=street.LEVEL
SKY="Content/Bench/Court/Daylight/MI_BrokenCloud.uasset"
read=street.read


def sources():
    yield street.COPY,CORE[0]
    yield street.COPY,CORE[1]
    yield street.COPY,LEVEL
    for root,folders in ((KIT,("Config","data","Content")),
                         (street.COPY,("Binaries/Win64",street.MATS,street.DEST+"/Parcels"))):
        for folder in folders:
            for f in sorted((root/folder).rglob("*")):
                if f.is_file() and f.suffix not in (".pdb",".pyc"):
                    yield root,f.relative_to(root).as_posix()


def copy():
    if INDEX.exists():
        raise ValueError("Prior lighting study exists")
    independent(COPY,WORK).mkdir(parents=True,exist_ok=True)
    files={}
    for root,key in sources():
        if key in files:
            raise ValueError(key)
        src=root/key
        dst=independent(COPY/key,COPY)
        if not dst.exists():
            dst.parent.mkdir(parents=True,exist_ok=True)
            with src.open("rb") as inp,dst.open("xb") as out:
                shutil.copyfileobj(inp,out,1024*1024)
        sha=digest(src)
        if sha!=digest(dst):
            raise ValueError(key)
        files[key]=[sha,dst.stat().st_mtime_ns]
    loss=read(street.WORK/"Loss/report.json")
    runtime=read(street.INDEX)["runtime"]
    known={**loss["files"],LEVEL:loss["map"],**runtime["signatures"],CORE[1]:runtime["launcher"]}
    for key,sha in known.items():
        if files[key][0]!=sha:
            raise ValueError("Unexpected source "+key)
    independent(INDEX,WORK).write_text(json.dumps(dict(files=files,runtime=runtime),indent=1))


def check(full=False,reset=False):
    doc=read(INDEX)
    for key,(sha,stamp) in doc["files"].items():
        p=independent(COPY/key,COPY)
        if key==LEVEL:
            if digest(p)!=sha and digest(p)!=read(WORK/"street.json")["map"]:
                raise ValueError("Inspect unrecorded street edit")
            if reset:
                if digest(street.COPY/key)!=sha:
                    raise ValueError("Source map changed")
                shutil.copyfile(street.COPY/key,p)
        elif p.stat().st_mtime_ns!=stamp or (full or key in CORE) and digest(p)!=sha:
            raise ValueError("Private package changed "+key)
    for p in (COPY/"Content").rglob("*"):
        if p.is_file() and independent(p,COPY).relative_to(COPY).as_posix() not in doc["files"] and p!=COPY/SKY:
            raise ValueError(p)
    print("PASS",len(doc["files"]),"isolated files, build",doc["runtime"]["build"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    p.add_argument("--full",action="store_true")
    p.add_argument("--reset",action="store_true")
    a=p.parse_args()
    if a.copy:
        copy()
    check(a.full,a.reset)
