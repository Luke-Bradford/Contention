"""Private, material-only Battle comparison against both checked village houses."""
from pathlib import Path
import argparse
from linden_project import TRIAL as BASE,WORK as CORNER,MESH as HIP,verify as corner_check
from rose_project import WORK as ROSE,MESH as GABLE,HERE,FIELD,digest,read,independent
from verge_project import copy_files,check_files

WORK=FIELD/"Reveal"
TRIAL=WORK/"Trial"
DEST="Content/Bench/Field/Reveal"
HOUSES={GABLE:ROSE,HIP:CORNER}


def verify(create=False,full=False,importing=False):
    corner_check(full=False)
    if create and not (WORK/"copy.json").exists():
        copy_files(BASE,WORK,set(HOUSES))
    check_files(BASE,WORK,set() if create else set(HOUSES),DEST,full)
    for mesh,root in HOUSES.items():
        if digest(BASE/mesh)!=read(root/"packages.json")["files"][mesh]:
            raise ValueError("Use the matched village control")
    if create or importing:
        return
    data=read(WORK/"packages.json")
    files={p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}|set(HOUSES)
    if set(data["files"])!=files:
        raise ValueError("Check the two revised materials and bindings")
    for p,expected in data["files"].items():
        if digest(independent(TRIAL/p,TRIAL))!=expected:
            raise ValueError("Changed package "+p)
    for p,expected in data["sources"].items():
        if digest(Path(p))!=expected:
            raise ValueError("Rebuild for "+p)
    for mesh,root in HOUSES.items():
        old=read(root/"packages.json")
        check_binding(old["bindings"],data["bindings"][mesh])
        if old["walls_cm"]!=data["walls_cm"][mesh] or data["files"][mesh]==old["files"][mesh]:
            raise ValueError("Recheck model and wall registration")
    print("PASS two private houses with 2 updated slots each")


def check_binding(orig,new):
    if {k:v for k,v in orig.items() if k!="materials"}!={k:v for k,v in new.items() if k!="materials"}:
        changed={k:(orig.get(k),new.get(k)) for k in (set(orig)|set(new))-{"materials"}
                 if orig.get(k)!=new.get(k)}
        raise ValueError("Mesh metadata changed "+str(changed))
    for slot,a,b in zip(orig["slots"],orig["materials"],new["materials"],strict=True):
        if slot in ("Glass","Lime"):
            if not b.startswith("/Game/Bench/Field/Reveal/") or a==b:
                raise ValueError("Missing treatment "+slot)
        elif b!=a:
            raise ValueError("Unexpected change "+slot)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("copy","full","importing"):
        parser.add_argument("--"+name,action="store_true")
    opt=parser.parse_args()
    verify(opt.copy,opt.full,opt.importing)
