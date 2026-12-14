"""Use the merged shared importer unchanged in a checkout that predates #759."""
from pathlib import Path
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"Saved/Court/Brodek"
REV="8d55820151b541642efce984f1298dcf30c52610"


def stage():
    dest=OUT/"Importer"
    dest.mkdir(exist_ok=True,parents=True)
    for file in ("asset_import.py","asset_import_rules.py"):
        merged=subprocess.check_output(["git","show",REV+":tools/unreal/"+file],cwd=ROOT)
        (dest/file).write_bytes(merged)
    sys.path.insert(0,str(dest))
    import asset_import_rules as rules
    doc=json.loads((OUT/"parts.json").read_text())
    for key,spec in doc["components"].items():
        record=rules.read_record(OUT/(spec["name"]+".json"))
        bounds=rules.expected_bounds_cm(record)
        assert not rules.problems(record,*bounds,spec["slots"])
        assert (OUT/(spec["name"]+".fbx")).is_file()
        for slot in record["slots"]:
            mat=spec["material_folder"].removeprefix("/Game/")
            p=ROOT/"Content"/mat/(spec["material_prefix"]+slot+".uasset")
            assert p.is_file(),p
        print("PASS",key,len(record["slots"]),"bindings")


if __name__=="__main__":
    stage()
