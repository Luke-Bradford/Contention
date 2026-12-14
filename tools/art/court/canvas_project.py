"""One material in a private copy of the verified Carry cast."""
from pathlib import Path
import argparse
from carry_project import (HERE,WORK as SOURCE,LEVEL,MODES,TEAMS,read,digest,independent,copy_files,
                           check_files,verify as verify_source)
WORK=SOURCE.parent/"Canvas"
TEXTILE="Content/Bench/Field/March/M_Travel.uasset"


def verify(mode,create=False,editing=False,full=False):
    if mode!="Individual":
        raise ValueError("Only the original varied group has accessories")
    home=WORK/mode
    trial=home/"Trial"
    base=SOURCE/mode/"Trial"
    if create:
        verify_source(mode)
        copy_files(base,home,{TEXTILE})
    check_files(base,home,{TEXTILE},"Content/Bench/Field/Canvas",full)
    if (trial/"Content/Bench/Field/Canvas").exists() or digest(trial/LEVEL)!=digest(base/LEVEL):
        raise ValueError("Inspect comparison level")
    record=home/"fit.json"
    expected=digest(base/TEXTILE)
    if record.is_file():
        data=read(record)
        if data["mode"]!=mode or set(data["files"])!={TEXTILE}:
            raise ValueError("Unexpected package")
        if not editing:
            for file,sha in data["inputs"].items():
                if digest(Path(file))!=sha:
                    raise ValueError("Rebuild "+file)
            if data["state"]!="saved" or data["files"][TEXTILE]==expected:
                raise ValueError("Incomplete bag")
            for k in ("actors","models"):
                if data[k]!=read(SOURCE/mode/"fit.json")[k]:
                    raise ValueError("Changed actor")
        expected=data["files"][TEXTILE]
    elif not (editing or create):
        raise ValueError("Missing material")
    if digest(independent(trial/TEXTILE,trial))!=expected:
        raise ValueError("Changed material")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["Individual"])
    for arg in ("create","editing","full"):
        p.add_argument("--"+arg,action="store_true")
    verify(**vars(p.parse_args()))
