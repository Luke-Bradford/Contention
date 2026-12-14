"""Read-only visual check for the two Court 12 R2 records from the integration run."""
from pathlib import Path
import argparse
import json

ROOT=Path(__file__).resolve().parents[3]
PROOF=ROOT/"Saved/Court/Proof"
FOLDER="/Game/Bench/Court/Proof"
MODELS={0:("SM_Court12_R2","SM_court12"),2:("SM_Court12_R2_Structural","SM_court12_s2")}


def read(path):
    return json.loads(path.read_bytes())


def problems(rows):
    if len(rows)!=2 or {item["state"] for item in rows}!=set(MODELS):
        return ["Need the intact and structural Court 12 records exactly once"]
    errors=[]
    for item in rows:
        record,package=MODELS[item["state"]]
        expected="/Game/Environment/Buildings/Meshes/"+package+"."+package
        if item["asset"]!=expected or item["record"]!=record or not item["nanite"]:
            errors.append(record+" has the wrong destination, source or Nanite setting")
        slots=read(PROOF/(record+".json"))["slots"]
        if item["slots"]!=slots or len(item["materials"])!=len(slots):
            errors.append(record+" has a different slot list")
            continue
        bad=[]
        grid=[]
        for slot,material in zip(slots,item["materials"]):
            name="M_Court_"+slot
            path=FOLDER+"/"+name
            if not (ROOT/"Content"/(path.removeprefix("/Game/")+".uasset")).is_file():
                errors.append("Missing "+path)
            if material!=path+"."+name:
                bad.append(slot)
            if "WorldGridMaterial" in material:
                grid.append(slot)
        if bad:
            errors.append(f"{record} uses {len(bad)} of {len(slots)} materials outside the expected Proof paths")
        if grid:
            errors.append(record+" shows the editor grid on "+", ".join(grid))
        if sorted(grid)!=sorted(item["unbound_slots"]):
            errors.append(record+" fallback report disagrees with actual material paths")
    return errors


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("report",type=Path,nargs="?",default=Path("D:/Contention/work/760/import.json"))
    failures=problems(read(args.parse_args().report))
    if failures:
        raise SystemExit("\n".join([*failures,"Reimport with CONTENTION_HANDOFF_MATS="+FOLDER]))
    print("Both Court 12 states bind all the expected Proof materials.")
