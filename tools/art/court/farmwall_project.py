"""Private reference and trial for the existing procedural farm wall."""
from pathlib import Path
import argparse,csv
from tilebed_project import (HERE,WORK as ROOF,TRIAL as BASE,BARN,FIELD,LEVEL,MAP,SPARE,TIMBER,
                             independent,digest,read,copy_files,check_files,checked)
from apron_project import DRESSING

WORK=FIELD/"Farmwall"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/Farmwall"
NAMES=("Fieldstone","Concrete")
SLOTS={"Content/Environment/Dressing/MI_"+n+".uasset" for n in NAMES}
LINE=[[166,350],[246,350],[246,420],[166,420],[166,350]]


def survey(source=BASE):
    data,plan=(read(source/p) for p in (MAP,DRESSING))
    wall,=[f for f in data["features"] if f["id"]=="wall_farmyard"]
    farm,=[a for a in plan["areas"] if a["id"]=="farm"]
    with (source/"data/features.csv").open(encoding="utf-8-sig") as f:
        h,=[float(row["height_m"]) for row in csv.DictReader(f) if row["id"]=="wall"]
    if (wall["line"]!=LINE or wall["type"]!="wall" or h!=1.2 or
            not any(item["asset"]=="wall_fieldstone" and item["cover_pct"]==100 for item in farm["items"])
            or any(min(x for x,y in r["crest"])-r["half_width_m"]<250 for r in data["relief"])):
        raise ValueError("Check wall, grade and dressing")
    return [[x+1,y+1] for x,y in LINE]


def verify(create=False,importing=False,full=False):
    roof=checked()
    if (digest(BASE/BARN)!=roof["states"]["Laid"]["sha"] or
            read(ROOF/"registry.json")["packages"]!=digest(ROOF/"packages.json")):
        raise ValueError("Reopen the intact roof first")
    if create:
        copy_files(BASE,WORK,SLOTS)
    check_files(BASE,WORK,SLOTS,DEST,full)
    survey()
    for key in (MAP,LEVEL,BARN,SPARE,TIMBER,DRESSING):
        if digest(BASE/key)!=digest(TRIAL/key):
            raise ValueError("Unexpected edit "+key)
    if create or importing:
        return
    record=read(WORK/"packages.json")
    expected=SLOTS|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    if (record["roof"]!=digest(ROOF/"packages.json") or set(record["files"])!=expected or
            any(digest(TRIAL/k)==digest(BASE/k) for k in SLOTS)):
        raise ValueError("Inspect farm wall bindings")
    for k,sha in record["files"].items():
        if digest(independent(TRIAL/k,TRIAL))!=sha:
            raise ValueError(k)
    for name,sha in record["sources"].items():
        if digest(Path(name))!=sha:
            raise ValueError("Regenerate "+name)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for flag in ("copy","importing","full"):
        p.add_argument("--"+flag,action="store_true")
    args=p.parse_args()
    verify(args.copy,args.importing,args.full)
