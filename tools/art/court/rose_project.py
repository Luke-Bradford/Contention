"""One independent village copy with the checked Timber comparison as the control."""
from pathlib import Path
import argparse
import json
import subprocess
from picket_project import FIELD,HERE,TRIAL as SOURCE,read,digest,verify as picket,independent
from verge_project import copy_files,check_files,apply_build,PIN
from car_plot_survey import SITE,OUT as SURVEY

WORK=FIELD/"Rose"
BUILD=WORK/"Build"
TRIAL=WORK/"Trial"
REFERENCE=WORK/"Original"
CONTROL=REFERENCE/"Trial"
DEST="Content/Bench/Field/Rose"
NAME="SM_"+SITE
MESH="Content/Environment/Buildings/Meshes/"+NAME+".uasset"


def pin(path):
    """Prepare a matched pair when Unreal has been rebuilt by a different lane."""
    source=Path(path).resolve()
    prior=FIELD/"Motor/runtime.json"
    previous=read(prior)["commit"]
    def git(*args):
        return subprocess.check_output(["git","-C",str(source),*args],text=True).strip()
    commit=git("rev-parse","HEAD")
    scope=("Source","Config","simcore","data/maps/greybox_01","tools/unreal","Contention.uproject")
    changes=git("diff","--name-only",previous,commit,"--",*scope).splitlines()
    if set(changes)-{"Source/Contention/Private/ContentionPropsTests.cpp"} or git("status","--porcelain","--untracked-files=no","--",*scope):
        raise ValueError("Review the presentation delta before changing runtimes")
    if (WORK/"packages.json").exists():
        raise ValueError("Archive the already imported comparison before changing runtime")
    if not (REFERENCE/"copy.json").exists():
        copy_files(SOURCE,REFERENCE,{MESH})
    for base in (REFERENCE,WORK):
        check_files(SOURCE,base,set(),DEST,True)
        apply_build(source,base,prior,previous)
        info=read(base/"runtime.json")
        info.update(commit=commit,baseline=previous,changes=changes)
        (base/"runtime.json").write_text(json.dumps(info,indent=1))
    print("PASS matching private runtime",commit,info["build"],changes)


def paired(full=False):
    check_files(SOURCE,REFERENCE,set(),DEST,full)
    if any(digest(CONTROL/key)!=digest(TRIAL/key) for key in PIN):
        raise ValueError("Use the same Unreal modules in both projects")
    if read(REFERENCE/"runtime.json")!=read(WORK/"runtime.json"):
        raise ValueError("Unmatched game builds")
    print("PASS original and Rose private build")


def verify(create=False,full=False,importing=False):
    picket("Timber")
    if create and not (WORK/"copy.json").exists():
        copy_files(SOURCE,WORK,{MESH})
    check_files(SOURCE,WORK,{MESH} if not create else set(),DEST,full)
    if not create:
        paired(full)
    if not importing and not create:
        data=read(WORK/"packages.json")
        paths={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}|{MESH}
        if set(data["files"])!=paths:
            raise ValueError("Check expected house assets")
        for path,expected in data["files"].items():
            if digest(independent(TRIAL/path,TRIAL))!=expected:
                raise ValueError(path)
        for path,expected in data["sources"].items():
            if digest(Path(path))!=expected:
                raise ValueError("Stale source "+path)
    print("PASS independent Rose trial")


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--copy",dest="create",action="store_true")
    a.add_argument("--full",action="store_true")
    a.add_argument("--importing",action="store_true")
    a.add_argument("--runtime")
    args=vars(a.parse_args())
    source=args.pop("runtime")
    if source:
        picket("Timber")
        pin(source)
        args["importing"]=True
    verify(**args)
