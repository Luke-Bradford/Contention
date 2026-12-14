"""An isolated paint comparison. Retain the moving unit and two versions of the parked group."""
from pathlib import Path
import argparse,json,shutil
import drive_project as drive
import rim_project as rim
from rim_project import PAINT, HERE, read, digest, independent, copy_files, check_files

WORK=drive.WORK.parent/"Enamel"
BUILD=WORK/"Build"
OUT="Content/Bench/Field/Enamel"
MAP=OUT+"/T_Enamel.uasset"
SOURCES={"Current":drive.WORK/"Current","Tyre":rim.WORK/"Tyre","Identical":rim.WORK/"Identical"}
SOURCES["Ochre"]=rim.WORK/"Identical"
for name in ("Control","Stock"):SOURCES[name]=rim.WORK/name
MODES=tuple(SOURCES)
LEGACY=("Control","Stock")
COATS={f"Content/Bench/Field/Fleet/MI_Transport_{i}.uasset" for i in (11,32)}
RECOAT=COATS|{drive.LEVEL}
INPUTS=("enamel_mask.py","enamel_faces.py","enamel_import.py","enamel.ush","fabric.ush","rim.ush","fleet_livery.py")


def signatures():
    return {str(path):digest(path) for path in [*(HERE/s for s in INPUTS),BUILD/"layers.json",BUILD/"T_Enamel.tga"]}


def stage(mode,create=False,initial=False,install=False,full=False):
    source=SOURCES[mode]
    home=WORK/mode
    trial=home/"Trial"
    report=home/"model.json"
    options=RECOAT if mode=="Ochre" else set()
    if create:
        if mode=="Current":drive.verify(mode)
        else:rim.verify(source.name)
        copy_files(source/"Trial",home,{PAINT}|options)
    runtime=drive.runtime()
    pinned=independent(home/"runtime.json",home)
    if not pinned.exists():
        originals=read(home/"copy.json")
        for key,sha in runtime["data"].items():
            if originals[key][0]!=sha:raise ValueError("Incompatible runtime "+key)
        for key,sha in runtime["signatures"].items():
            dst=independent(trial/key,trial)
            if digest(dst) not in (sha,originals[key][0]):raise ValueError(key)
            if digest(dst)!=sha:shutil.copyfile(drive.RUNTIME/key,dst)
        pinned.write_text(json.dumps(runtime,indent=1))
    if read(pinned)!=runtime:raise ValueError("Changed runtime")
    check_files(source/"Trial",home,{PAINT}|options,OUT,full)
    for p in {drive.LEVEL,drive.ASSET,rim.CAB}-options:
        if digest(trial/p)!=digest(source/"Trial"/p):raise ValueError("Different "+p)
    material=independent(trial/PAINT,trial)
    extra=independent(trial/MAP,trial)
    prior=digest(source/"Trial"/PAINT)
    if {p for p in (trial/OUT).rglob("*") if p.is_file()}-{extra}:raise ValueError("Unexpected package")
    if mode in LEGACY:
        if install or digest(material)!=prior or extra.exists():raise ValueError("Check original material")
        if create:record(mode)
        if read(report)!=summary(mode):raise ValueError("Check original")
        return
    if create or initial:
        if report.exists() or extra.exists() or digest(material)!=prior:raise ValueError("Expected fresh copy")
        return
    if install:
        if mode=="Current":raise ValueError("Use the editor for Current")
        stage("Current")
        for key in (PAINT,MAP):
            dst=independent(trial/key,trial)
            dst.parent.mkdir(exist_ok=True,parents=True)
            if dst.exists() and digest(dst) not in (prior,digest(WORK/"Current"/"Trial"/key),
                                                     (read(report)["files"].get(key) if report.exists() else None)):
                raise ValueError("Unexpected "+key)
            shutil.copyfile(WORK/"Current"/"Trial"/key,dst)
        if mode=="Ochre":
            if any(digest(trial/p)!=digest(source/"Trial"/p) for p in options):raise ValueError("Expected original lineup")
            return
        record(mode)
    if mode=="Ochre" and any(digest(trial/p)==digest(source/"Trial"/p) for p in options):
        raise ValueError("Expected saved ochre variants")
    if read(report)!=summary(mode) or digest(material)==prior:raise ValueError("Rebuild paint "+mode)
    if mode!="Current" and read(report)["files"]!=read(WORK/"Current"/"model.json")["files"]:
        raise ValueError("Different master material")
    if digest(BUILD/"T_Enamel.tga")!=read(BUILD/"layers.json")["output"]:raise ValueError("Changed bake")


def summary(mode):
    trial=WORK/mode/"Trial"
    inputs=signatures()
    if mode=="Ochre":
        for p in [HERE/"enamel_ochre.py",WORK/mode/"roster.json",*(trial/p for p in RECOAT)]:
            inputs[str(p)]=digest(p)
    return dict(mode=mode,base=digest(SOURCES[mode]/"model.json"),inputs=inputs,
                files={key:digest(independent(trial/key,trial)) for key in ((PAINT,) if mode in LEGACY else (PAINT,MAP))})


def record(mode):
    independent(WORK/mode/"model.json",WORK/mode).write_text(json.dumps(summary(mode),indent=1))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for flag in ("create","initial","install","full"):parser.add_argument("--"+flag,action="store_true")
    stage(**vars(parser.parse_args()))
