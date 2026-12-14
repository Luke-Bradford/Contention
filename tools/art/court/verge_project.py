"""Independent plant trial. All buildings and Battle data come from the checked Homes trial."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
from field_snapshot import ROOT,CORE,FIELD,TRIAL,independent,digest,verify

WORK=FIELD/"Verge"
COPY=WORK/"Trial"
BUILD=FIELD/"Build"
MODELS=tuple(f"SM_{key}_{i}" for key,count in (("hedge",7),("grass",3),("tussock",1)) for i in range(count))
FOLDER="Content/Environment/Dressing/Meshes"
SPECIAL={FOLDER+"/"+k+".uasset" for k in MODELS}
DEST="Content/Bench/Field/Verge"
INDEX=WORK/"copy.json"


def originals(source):
    yield source/"Contention.uproject"
    for subtree in ("Binaries","Config","Content","data","tools/unreal"):
        for src in sorted((source/subtree).rglob("*")):
            if src.is_file() and "__pycache__" not in src.parts:
                yield independent(src,source)


def copy_project():
    verify()
    if INDEX.exists():
        return check_project()
    copy_files(TRIAL,WORK,SPECIAL)


def copy_files(source,work,models):
    index=work/"copy.json"
    trial=work/"Trial"
    if index.exists() or trial.resolve()==source.resolve() or not work.is_relative_to(FIELD):
        raise ValueError("Expected fresh trial within the art area")
    data={}
    for src in originals(source):
        key=src.relative_to(source).as_posix()
        dest=independent(trial/key,trial)
        if not dest.exists():
            dest.parent.mkdir(exist_ok=True,parents=True)
            with src.open("rb") as i,dest.open("xb") as o:
                shutil.copyfileobj(i,o,1024*1024)
        sha=digest(src)
        if digest(dest)!=sha:
            raise ValueError("Inspect partial trial "+key)
        data[key]=[sha,src.stat().st_mtime_ns,dest.stat().st_mtime_ns]
    if not models<=set(data):
        raise ValueError("Missing plants")
    independent(index,work).write_text(json.dumps(data,indent=1))
    print("Copied and hashed",len(data),"independent Battle files")


RUNTIME=WORK/"runtime.json"
MODULES=("UnrealEditor-Contention.dll","UnrealEditor-ContentionEditor.dll","ContentionEditor.target","UnrealEditor.modules")
PIN=tuple("Binaries/Win64/"+n for n in MODULES)+("Config/DefaultGame.ini",)


def pin_runtime(source):
    check_project()
    apply_build(source,WORK,FIELD/"runtime.json")
    check_project()


def apply_build(source,work,prior,prior_commit=None):
    """Use an existing matching build for both the original cover and the comparison."""
    trial=work/"Trial"
    source=Path(source).resolve()
    if source!=ROOT and source.parent!=ROOT/".claude/worktrees":
        raise ValueError("Use a built Contention checkout")
    earlier=Path(json.loads(prior.read_bytes())["source"])
    contract=(*CORE[:2],*CORE[4:7],"Config/DefaultEngine.ini","Source/Contention/Private/ContentionMapViewProps.cpp",
                "Source/Contention/Private/ContentionMapView.cpp","Source/Contention/Private/ContentionCover.cpp",
                "Source/Contention/Private/ContentionDressing.cpp","Source/Contention/Private/ContentionStreetTrees.cpp",
                "Source/Contention/Private/ContentionCivilFleet.cpp","Source/Contention/Public/ContentionCivilFleet.h")
    for rel in contract:
        if earlier.is_dir():
            same=digest(source/rel)==digest(earlier/rel)
        elif prior_commit:
            # The Unreal lane removes merged worktrees. Compare the retained
            # commit with the actual candidate files, allowing Git's CRLF conversion.
            blob=subprocess.check_output(["git","-C",str(ROOT),"show",prior_commit+":"+rel])
            same=blob.replace(b"\r\n",b"\n")==(source/rel).read_bytes().replace(b"\r\n",b"\n")
        else:
            raise ValueError("A retained source revision is required for "+str(earlier))
        if not same:
            raise ValueError("Recheck presentation contract "+rel)
    build=json.loads((source/PIN[3]).read_bytes())
    if build["Modules"]!={"Contention":MODULES[0],"ContentionEditor":MODULES[1]}:
        raise ValueError(build)
    hashes={p:digest(source/p) for p in PIN}
    for key in PIN:
        shutil.copyfile(source/key,independent(trial/key,trial))
    independent(work/"runtime.json",work).write_text(json.dumps(dict(source=str(source),build=build["BuildId"],signatures=hashes),indent=1))


def check_project(full=False):
    verify()
    check_files(TRIAL,WORK,SPECIAL,DEST,full)


def check_files(source,work,models,materials,full,additions=()):
    trial=work/"Trial"
    index=work/"copy.json"
    runtime=work/"runtime.json"
    data=json.loads(index.read_bytes())
    pinned={}
    if runtime.exists():
        pinned=json.loads(runtime.read_bytes())["signatures"]
        if set(pinned)!=set(PIN):
            raise ValueError("Incomplete trial build")
    for key,(sha,stamp,copy_stamp) in data.items():
        src=independent(source/key,source)
        dest=independent(trial/key,trial)
        if src.stat().st_mtime_ns!=stamp or (full and digest(src)!=sha):
            raise ValueError("Original changed "+key)
        if key in pinned:
            if digest(dest)!=pinned[key]:
                raise ValueError("Mismatched trial build "+key)
        elif key not in models and (dest.stat().st_mtime_ns!=copy_stamp or dest.stat().st_size!=src.stat().st_size
                                  or (full and digest(dest)!=sha)):
            raise ValueError("Test setup changed "+key)
    actual={p.relative_to(trial).as_posix() for p in (trial/"Content").rglob("*") if p.is_file()
            and not p.is_relative_to(trial/materials)}
    for n in additions:
        independent(trial/n,trial)
    if actual!=({n for n in data if n.startswith("Content/")}|set(additions)):
        raise ValueError("Unexpected packages in vegetation trial")
    for p in (trial/materials).rglob("*"):
        independent(p,trial)
    print("PASS isolated plant project")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--copy",action="store_true")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--runtime")
    args=parser.parse_args()
    if args.copy:
        copy_project()
    elif args.runtime:
        pin_runtime(args.runtime)
    else:
        check_project(args.full)
