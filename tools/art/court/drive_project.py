"""Isolate the starting Battle vehicle, using the revised cab and the existing player controls."""
from pathlib import Path
import argparse, hashlib, json, shutil
from rim_project import WORK as RIM, HERE, BUILD, read, digest, independent, verify as parked
from rim_runtime import SCENARIO
from fleet_project import CLEAN, LEVEL
from motor_project import ASSET, SOURCE, WORK as MOTOR
from verge_project import PIN, copy_files, check_files

WORK=RIM.parent/"Drive"
SOURCE_COPY=RIM/"Tyre/Trial"
MODES=("Original","Current")
RUNTIME=WORK/"Runtime861"
COMMIT="ee5b77a30fc714a4ca6ebc7bde7d95b65ac96b26"
CHECKSUM="21ffb243510633aa039cd4756214d5ffb15754f4de50fabf00db69b9e5081ade"
CLEAN_MAP="2e7d6bab520b5f6aeea9dbdd3c0d7177cd0f2534896aad8fee1144f3af1e0c74"
INSTALLED="ce552192b03409a182360ce6e3120809096809b956ad8236cf706c153d9266ac"
PAINT="/Game/Bench/Field/Fleet/MI_Transport_11.MI_Transport_11"


def runtime():
    files={p.relative_to(RUNTIME).as_posix():digest(independent(p,RUNTIME))
           for p in RUNTIME.rglob("*") if p.is_file()}
    if hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()!=CHECKSUM:
        raise ValueError("Unexpected 861 files")
    return dict(source=str(RUNTIME),commit=COMMIT,build=read(RUNTIME/PIN[3])["BuildId"],
                signatures={p:files[p] for p in PIN},
                data={p:v for p,v in files.items() if p not in PIN and not p.startswith("data/maps/proof_court/")})


def stage(mode,create=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    if create:
        parked("Tyre")
        copy_files(SOURCE_COPY,home,{ASSET,LEVEL})
    record=independent(home/"runtime.json",home)
    if record.exists():raise ValueError("Already staged")
    doc=runtime()
    data=read(home/"copy.json")
    if any(data[p][0]!=v for p,v in doc["data"].items()):
        raise ValueError("Check map, launcher and runtime data")
    changes={p:(RUNTIME/p,v) for p,v in doc["signatures"].items()}
    changes[LEVEL]=(independent(CLEAN/LEVEL,CLEAN),CLEAN_MAP)
    if mode=="Original":changes[ASSET]=(independent(SOURCE/ASSET,SOURCE),INSTALLED)
    for p,(source,sha) in changes.items():
        if digest(source)!=sha or digest(independent(trial/p,trial)) not in (sha,data[p][0]):
            raise ValueError("Unexpected private input "+p)
    for p,(source,sha) in changes.items():
        if digest(trial/p)!=sha:shutil.copyfile(source,independent(trial/p,trial))
    record.write_text(json.dumps(doc,indent=1))


def body(mode):
    return WORK/mode/"model.json"


def verify(mode,full=False,initial=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    record=runtime()
    if read(home/"runtime.json")!=record:raise ValueError("Runtime data")
    check_files(SOURCE_COPY,home,{ASSET,LEVEL},"Content/Bench/Field/Drive",full)
    if (trial/"Content/Bench/Field/Drive").exists():raise ValueError("Unexpected packages")
    if digest(trial/LEVEL)!=CLEAN_MAP:raise ValueError("Unexpected parked level")
    for key,sha in record["data"].items():
        if digest(trial/key)!=sha:raise ValueError("Different data "+key)
    expected={k for k in record["data"] if k.startswith("data/")}
    if {p.relative_to(trial).as_posix() for p in (trial/"data").rglob("*") if p.is_file()}!=expected:
        raise ValueError("Additional slice data")
    before=INSTALLED if mode=="Original" else read(MOTOR/"body.json")["body"]
    if initial:
        if body(mode).exists():raise ValueError("Already imported")
        after=before
    else:
        report=read(body(mode))
        after=report["after"]
        if (report["before"]!=before or (before==after)!=(mode=="Original") or report["mode"]!=mode
            or report["importer"]!=digest(HERE/"drive_import.py") or report["plan"]!=digest(BUILD/"wheels.json")
            or report["runtime"]!=digest(home/"runtime.json")):
            raise ValueError("Stale vehicle record")
    if digest(independent(trial/ASSET,trial))!=after:raise ValueError("Changed body")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for opt in ("create","stage","initial","full"):parser.add_argument("--"+opt,action="store_true")
    a=parser.parse_args()
    if a.create or a.stage:stage(a.mode,a.create)
    verify(a.mode,a.full,a.initial or a.create or a.stage)
