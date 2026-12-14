"""Paired copies for two live infantry roles and a fixed pose check."""
import argparse
from tilebed_project import HERE,TRIAL as BASE,WORK as REFERENCE,FIELD,LEVEL,MAP,read,digest,independent,copy_files,check_files
from kit_project import SOURCE

WORK=FIELD/"Sleeve"
BUILD=WORK/"Build"
TEAMS=("adc","edp")
MODES=("Control","Tailored")
DEST="Content/Bench/Field/Sleeve"
MESH={t:f"Content/Units/Soldiers/SK_Soldier_{t}_0.uasset" for t in TEAMS}
CHANGE={LEVEL,*MESH.values()}


def verify(mode,create=False,editing=False,full=False):
    if mode not in MODES:
        raise ValueError(mode)
    work=WORK/mode
    trial=work/"Trial"
    if read(REFERENCE/"registry.json")["packages"]!=digest(REFERENCE/"packages.json"):
        raise ValueError("Source copy drift")
    if create:
        copy_files(BASE,work,CHANGE)
    check_files(BASE,work,CHANGE,DEST,full)
    if digest(trial/MAP)!=digest(BASE/MAP):
        raise ValueError(MAP)
    paths=CHANGE|{p.relative_to(trial).as_posix() for p in (trial/DEST).rglob("*") if p.is_file()}
    if (work/"record.json").exists():
        rec=read(work/"record.json")
        hashes=rec["files"]
        if mode!=rec["mode"]:
            raise ValueError(mode)
        if not editing:
            for source,sha in rec["inputs"].items():
                if digest(independent(HERE/source,HERE))!=sha:
                    raise ValueError(source)
            if mode=="Tailored" and rec["build"]!=digest(BUILD/"report.json"):
                raise ValueError("Reimport character")
            for file in MESH.values():
                if (digest(trial/file)==digest(BASE/file))!=(mode=="Control"):
                    raise ValueError("Role "+file)
    elif create or editing:
        hashes={k:digest(BASE/k) for k in CHANGE}
    else:
        raise ValueError("Missing infantry readback")
    if set(hashes)!=paths or any(digest(independent(trial/p,trial))!=sha for p,sha in hashes.items()):
        raise ValueError("Private infantry trial drift")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=MODES)
    for arg in ("create","editing","full"):
        parser.add_argument("--"+arg,action="store_true")
    verify(**vars(parser.parse_args()))
