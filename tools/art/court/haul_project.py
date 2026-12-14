"""Roof models only. Match the earlier private number and door layout."""
from pathlib import Path
import argparse,json
import footboard_project as prior
from footboard_project import HERE,MAP,read,digest,independent,copy_files,check_files,CAB

WORK=prior.WORK.parent/"Haul"
BUILD=WORK/"Build"
PLAN=BUILD/"cargo.json"
DEST="Content/Bench/Field/Haul"
FROM={"Repeat":"Ochre","Packed":"Ochre","Mixed":"Tyre"}
KINDS={"11":"Camp","22":"Canvas","32":"Storm"}


def ids(mode):
    return list(KINDS)[1:] if mode=="Mixed" else list(KINDS)


def sources(mode):
    return prior.WORK/FROM[mode]


def stamp(mode):
    files=[sources(mode)/"model.json",HERE/"haul_project.py"]
    if mode!="Repeat":
        files.extend((PLAN,HERE/"haul_import.py",HERE/"import_court.py",HERE/"fleet_livery.py",
                      HERE/"haul.ush",HERE/"fabric.ush"))
    return {str(p):digest(p) for p in files}


def verify(mode,create=False,initial=False,full=False):
    home=WORK/mode
    trial=home/"Trial"
    source=sources(mode)/"Trial"
    original=mode=="Repeat"
    keys=set() if original else {MAP}
    if create:
        prior.verify(FROM[mode])
        copy_files(source,home,keys)
    check_files(source,home,keys,DEST,full)
    info=read(home/"copy.json")
    packages={p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    source_record=read(sources(mode)/"model.json")
    if digest(trial/CAB)!=source_record["files"][CAB]:raise ValueError("Changed cab")
    record=independent(home/"model.json",home)
    if original:
        doc=dict(mode=mode,inputs=stamp(mode),files={})
        if create:record.write_text(json.dumps(doc,indent=1))
        if doc!=read(record) or packages:raise ValueError("Control changed")
        return
    if create or initial:
        if packages or record.exists() or digest(trial/MAP)!=info[MAP][0]:raise ValueError("Check fresh copy")
        return
    data=read(record)
    expected={DEST+"/SM_Haul_"+KINDS[key]+".uasset" for key in ids(mode)}|{DEST+"/M_Haul.uasset"}
    if (packages!=expected or data["mode"]!=mode or data["inputs"]!=stamp(mode)
        or data["files"]!={p:digest(independent(trial/p,trial)) for p in packages|keys}
        or digest(trial/MAP)==info[MAP][0]):raise ValueError("Unexpected roof packages "+mode)
    for path,sha in read(PLAN)["files"].items():
        if digest(Path(path))!=sha:raise ValueError("Rebuild "+path)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=FROM)
    for flag in ("create","initial","full"):parser.add_argument("--"+flag,action="store_true")
    verify(**vars(parser.parse_args()))
