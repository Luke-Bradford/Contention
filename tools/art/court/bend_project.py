"""Private clones of the verified Stride groups and a matched kneeling pair."""
from pathlib import Path
import argparse
from stride_project import (HERE,WORK as SOURCE,BUILD as PREVIOUS,UNIFORMS,TEAMS,LEVEL,MODES,MESH,FILES,
                            PARENTS,read,digest,independent,copy_files,check_files,verify as original)
WORK=SOURCE.parent/"Bend"
BUILD=WORK/"Build"
POSES=("Reference","Kneel")
RUNS=(*MODES,*POSES)


def parent(mode):
    if mode in MODES:return SOURCE/mode
    if mode=="Reference":return SOURCE/"Individual"
    if mode=="Kneel":return WORK/"Individual"
    raise ValueError(mode)


def verify(mode,create=False,editing=False,full=False):
    home=WORK/mode
    trial=home/"Trial"
    base=parent(mode)/"Trial"
    changed={LEVEL} if mode in POSES else FILES
    if create:
        (verify if mode=="Kneel" else original)(parent(mode).name)
        copy_files(base,home,changed)
    check_files(base,home,changed,"Content/Bench/Field/Bend",full)
    if (trial/"Content/Bench/Field/Bend").exists():
        raise ValueError("Extra materials")
    unchanged=FILES if mode in POSES else {LEVEL}
    if any(digest(trial/p)!=digest(base/p) for p in unchanged):
        raise ValueError("Inspect pose and body")
    record=home/"fit.json"
    if record.is_file():
        data=read(record)
        if data["mode"]!=mode:
            raise ValueError(mode)
        expected=data["files"]
        if not editing:
            for p,sha in data["inputs"].items():
                if digest(Path(p))!=sha:
                    raise ValueError("Reimport "+p)
            if data["state"]!="saved" or any(expected[k]==digest(base/k) for k in changed):
                raise ValueError("Incomplete import")
    elif editing or create:
        expected={k:digest(base/k) for k in changed}
    else:
        raise ValueError("No import")
    if set(expected)!=changed or any(digest(independent(trial/k,trial))!=expected[k] for k in changed):
        raise ValueError("Inspect changed body")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=RUNS)
    for arg in ("create","editing","full"):
        p.add_argument("--"+arg,action="store_true")
    verify(**vars(p.parse_args()))
