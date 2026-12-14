"""An independent pair of private Battle projects with the same occupied starting transport."""
import json,argparse
from pathlib import Path
import footboard_project as base
from footboard_project import ASSET,PAINT,MAP,HERE,read,digest,independent,check_files,copy_files

WORK=base.WORK.parent/"Carrier"
SOURCE=base.WORK/"Current"
BUILD=WORK/"Build"
PLAN=BUILD/"carrier.json"
MODES=("Control","Current")
EDIT={ASSET,PAINT}
DEST="Content/Bench/Field/Carrier"


def signatures():
    return {str(p):digest(p) for p in (HERE/"carrier_project.py",HERE/"carrier_import.py",HERE/"carrier.ush",
            HERE/"footboard_metal.ush",HERE/"footboard_door.ush",HERE/"rim.ush",PLAN,SOURCE/"model.json",SOURCE/"normals.json",SOURCE/"basis.json")}


def verify(mode,create=False,initial=False,full=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    src=SOURCE/"Trial"
    report=independent(home/"model.json",home)
    if create:
        base.verify("Current")
        copy_files(src,home,EDIT)
    check_files(src,home,EDIT,DEST,full)
    if (trial/DEST).exists():raise ValueError("Unexpected content")
    items=read(home/"copy.json")
    original={k:items[k][0] for k in EDIT}
    if original!=read(SOURCE/"model.json")["files"] or digest(trial/MAP)!=items[MAP][0]:
        raise ValueError("Check the starting vehicle or Battle map")
    actual={k:digest(independent(trial/k,trial)) for k in EDIT}
    if mode=="Control":
        entry=dict(mode=mode,files=original,prior=digest(SOURCE/"model.json"))
        if create:report.write_text(json.dumps(entry,indent=1))
        if actual!=original or read(report)!=entry:raise ValueError("Control changed")
    elif initial or create:
        if report.exists() or actual!=original:raise ValueError("Expected an unmodified trial")
    else:
        info=read(report)
        if (info["mode"]!=mode or info["files"]!=actual or info["original"]!=original
            or info["inputs"]!=signatures() or any(actual[k]==original[k] for k in EDIT)):
            raise ValueError("Check carrier import")
        for path,sha in read(PLAN)["files"].items():
            if digest(Path(path))!=sha:raise ValueError("Changed "+path)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for flag in ("create","initial","full"):parser.add_argument("--"+flag,action="store_true")
    verify(**vars(parser.parse_args()))
