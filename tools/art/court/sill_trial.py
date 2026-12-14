"""Check component handoff and private Unreal readback without editing the source project."""
import argparse
from rose_project import WORK,BUILD,NAME,HERE,read,digest,independent
from rose_fit import check_importer
from reveal_project import TRIAL as SOURCE
from verge_project import copy_files,check_files

ROOT=WORK/"Sills"
CHECK=ROOT/"Check"
DIST=ROOT/"Distance"
EXTRA="Content/Bench/Field/Sills/Distance"


def check(create=False):
    if create and not (CHECK/"copy.json").exists():
        copy_files(SOURCE,CHECK,set())
    check_files(SOURCE,CHECK,set(),EXTRA,True)
    if create:
        return
    first=read(CHECK/"Import.json")
    manifest=read(DIST/"components.json")
    if (read(CHECK/"Readback.json")!=first or first["manifest"]!=digest(DIST/"components.json")
        or first["script"]!=digest(HERE/"sill_import.py") or first["importer"]!=check_importer()
        or manifest["source"]!=digest(ROOT/"RoseDistance.blend")
        or manifest["building"]!=digest(BUILD/(NAME+".json")) or manifest["script"]!=digest(HERE/"sill_export.py")):
        raise ValueError("Recheck the component handoff")
    for mode in ("Import","Readback"):
        raw=(CHECK/(mode+".log")).read_text(encoding="utf-8-sig")
        if ("Verified three sill models "+mode not in raw or "LogExit: Exiting." not in raw or
            any(flag in raw for flag in (": Error:","LogMaterial: Warning","Failed to compile Material"))):
            raise ValueError("Recheck "+mode)
    folder=CHECK/"Trial"/EXTRA
    packages={p.name:digest(independent(p,CHECK/"Trial")) for p in folder.rglob("*.uasset")}
    if first["files"]!=packages or len(packages)!=4 or set(first["bindings"])!={"ivy","grass","cut"}:
        raise ValueError("Check component package list")
    for style,entry in first["bindings"].items():
        record=manifest["components"][style]
        path=DIST/record["file"]
        if (read(path.with_suffix(".json"))!=record or digest(path)!=record["sha256"] or
            entry["triangles"]!=record["triangles"] or entry["hulls"] or entry["colours"]<10
            or entry["slots"]!=record["slots"] or entry["nanite"]):
            raise ValueError("Component mismatch "+style)
        print(style,entry["triangles"],"triangles",entry["colours"],"colours")
    if len({tuple(info["materials"]) for info in first["bindings"].values()})!=1:
        raise ValueError("Expected one common material")
    print("PASS three isolated decorative meshes after editor restart")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--copy",action="store_true")
    check(p.parse_args().copy)
