"""Isolate painted numbers from material variation on the new occupied vehicle."""
import argparse,json
import carrier_project as cab
from carrier_project import HERE,ASSET,PAINT,read,digest,independent,copy_files,check_files,MAP
from footboard_marks import trial
from fleet_livery import roster

WORK=cab.WORK.parent/"Fleetmark"
SOURCE=cab.WORK/"Current"
INSTANCE="Content/Bench/Field/Fleet/MI_Transport_11.uasset"
MODES=("Original","Number","Weather")
EDIT={PAINT,INSTANCE}


def settings(mode):
    if mode not in MODES:raise ValueError(mode)
    livery=roster()
    mark=trial()[livery["11" if mode=="Original" else "22"]["id"]]
    return dict(mark=mark,soil=livery["32" if mode=="Weather" else "11"]["film"],paint=livery["11"]["shade"])


def pins():
    return {f:digest(HERE/f) for f in ("fleetmark_project.py","fleetmark_import.py","footboard_marks.py",
        "fleet_livery.py","footboard_door.ush","carrier.ush")}


def verify(mode,create=False,initial=False,full=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    report=independent(home/"model.json",home)
    src=SOURCE/"Trial"
    if create:
        cab.verify("Current")
        copy_files(src,home,EDIT)
    check_files(src,home,EDIT,"Content/Bench/Field/Fleetmark",full)
    items=read(home/"copy.json")
    for key in [*EDIT,MAP,ASSET]:
        if items[key][0]!=digest(src/key):raise ValueError("Check source "+key)
    files={k:digest(independent(trial/k,trial)) for k in EDIT}
    original={k:items[k][0] for k in EDIT}
    if any(digest(trial/k)!=items[k][0] for k in (MAP,ASSET)):raise ValueError("Map or mesh changed")
    if mode=="Original":
        saved=dict(mode=mode,files=original,prior=digest(SOURCE/"model.json"),settings=settings(mode))
        if create:report.write_text(json.dumps(saved,indent=1))
        if files!=original or read(report)!=saved:raise ValueError("Check control")
    elif initial or create:
        if report.exists() or files!=original:raise ValueError("Use a fresh trial")
    else:
        expected=dict(mode=mode,files=files,prior=digest(SOURCE/"model.json"),settings=settings(mode),inputs=pins())
        if read(report)!=expected or any(files[k]==original[k] for k in EDIT):raise ValueError("Recheck marking")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    for key in ("create","initial","full"):p.add_argument("--"+key,action="store_true")
    verify(**vars(p.parse_args()))
