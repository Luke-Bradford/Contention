"""Independent tram works comparison. Only the private level and Fronts packages are writable."""
import argparse
import json
from pathlib import Path
import shutil
from field_snapshot import ROOT,FIELD,digest,independent,CORE
from loads_project import COPY as SOURCE,WORK as PREVIOUS,read,PIN,SCRIPTS

WORK=FIELD.parent/"Fronts"
COPY=WORK/"Trial"
LEVEL="Content/Maps/BenchmarkCourtWorks.umap"
MATS="Content/Bench/Court/Works"
DEST="Content/Bench/Court/Fronts"
MODES=("Even","Fronts","Loss")
INDEX=WORK/"originals.json"
BUILD=WORK/"Build"


def files():
    yield SOURCE,CORE[0]
    yield SOURCE,CORE[1]
    for key in ("Config","data","Binaries/Win64","Content/Environment/Street",
                "Content/Bench/Court/Proof","Content/Lighting","Content/Units",
                "Content/Characters","Content/Vfx","Content/Weapons",MATS):
        root=ROOT if key==MATS else SOURCE
        if not (root/key).is_dir():
            raise ValueError(key)
        for path in sorted((root/key).rglob("*")):
            if path.is_file() and path.suffix not in (".pyc",".pdb"):
                yield root,path.relative_to(root).as_posix()
    yield ROOT,LEVEL


def copy():
    if INDEX.exists():
        raise ValueError("Keep recorded original street")
    independent(COPY,WORK).mkdir(exist_ok=True,parents=True)
    data={}
    for src,key in files():
        old=src/key
        new=independent(COPY/key,COPY)
        if not new.exists():
            new.parent.mkdir(exist_ok=True,parents=True)
            with new.open("xb") as out,old.open("rb") as inp:
                shutil.copyfileobj(inp,out,1024*1024)
        sha=digest(new)
        if digest(old)!=sha:
            raise ValueError("Incomplete copy "+key)
        data[key]=[sha,new.stat().st_mtime_ns]
    runtime=read(PREVIOUS/"runtime.json")
    for key,sha in runtime["signatures"].items():
        if sha!=data[key][0]:
            raise ValueError(key)
    if runtime["launcher"]!=data[CORE[1]][0]:
        raise ValueError("Capture launcher changed")
    independent(INDEX,WORK).write_text(json.dumps(dict(files=data,runtime=runtime),indent=1))


def check(full=False):
    doc=read(INDEX)
    for key,(sha,stamp) in doc["files"].items():
        p=independent(COPY/key,COPY)
        if key==LEVEL:
            if digest(ROOT/key)!=sha:
                raise ValueError("Source map changed")
            continue
        if full and key.startswith(MATS+"/") and digest(ROOT/key)!=sha:
            raise ValueError("Original tram street package changed "+key)
        if p.stat().st_mtime_ns!=stamp or (full or key in PIN or key==CORE[1]) and digest(p)!=sha:
            raise ValueError("Private package changed "+key)
    for p in (COPY/"Content").rglob("*"):
        if p.is_file() and independent(p,COPY).relative_to(COPY).as_posix() not in doc["files"] and not p.is_relative_to(COPY/DEST):
            raise ValueError(p)
    print("PASS",len(doc["files"]),"project files, build",doc["runtime"]["build"])


def prepare(mode):
    # The editor receives a fresh copy of the same level on every pass.
    (WORK/mode).mkdir(exist_ok=True)
    dst=independent(COPY/LEVEL,COPY)
    if dst.exists() and digest(dst)!=read(INDEX)["files"][LEVEL][0]:
        if not any((WORK/k/"report.json").exists() and read(WORK/k/"report.json")["map"]==digest(dst)
                   for k in MODES):
            raise ValueError("Inspect unrecorded private edit")
    shutil.copyfile(ROOT/LEVEL,dst)
    if mode!="Even":
        for key,sha in read(BUILD/"verified.json").items():
            if digest(Path(key))!=sha:
                raise ValueError("Rebuild "+key)
    independent(WORK/"stage.txt",WORK).write_text(mode)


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
        prepare(a.stage)
