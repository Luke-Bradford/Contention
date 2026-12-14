"""A/B only. Reuse the previously built Bend bodies on the current animation set."""
import argparse,json,shutil
import bend_project as bend
import step_project as poses
from step_project import ROOT as PARENT,TRIAL as SOURCE,HERE,read,digest,independent,copy_files,check_files

ROOT=PARENT/"Fitted"
TRIAL=ROOT/"Trial"
RECORD=ROOT/"bindings.json"
REFERENCE=bend.WORK/"Individual/Trial"
MESH=bend.MESH


def moved():
    record=read(REFERENCE.parent/"fit.json")
    if set(record["files"])!=bend.FILES:raise ValueError("Check the fitted model inventory")
    return record["files"]


def inputs():
    return {str(p):digest(p) for p in (HERE/"step_fitted.py",HERE/"step_bind.py",
        poses.RECORD,REFERENCE.parent/"fit.json",bend.BUILD/"report.json")}


def verify(create=False,stage=False,full=False):
    if create:
        poses.verify()
        bend.verify("Individual")
        copy_files(SOURCE,ROOT,bend.FILES)
        for p,sha in moved().items():
            file=independent(REFERENCE/p,REFERENCE)
            if digest(file)!=sha:raise ValueError(p)
            shutil.copyfile(file,independent(TRIAL/p,TRIAL))
    check_files(SOURCE,ROOT,bend.FILES,"Content/Bench/Field/Unused",full)
    if (TRIAL/"Content/Bench/Field/Unused").exists():raise ValueError("Unexpected assets")
    for t,p in MESH.items():
        for suffix in ("_Skeleton","_PhysicsAsset"):
            k=p[:-7]+suffix+".uasset"
            if digest(REFERENCE/k)!=digest(TRIAL/k):raise ValueError(k)
    for key,sha in read(poses.RECORD)["files"].items():
        if digest(TRIAL/key)!=sha:raise ValueError("Animation mismatch")
    if stage or create:
        if RECORD.is_file():raise ValueError("Already switched wardrobe")
        expected=moved()
    else:
        note=read(RECORD)
        expected=note["files"]
        if note["inputs"]!=inputs() or set(expected)!=bend.FILES:raise ValueError("Check model import")
        for p,sha in moved().items():
            if (p in MESH.values())!=(sha!=expected[p]):raise ValueError("Inspect clothing binding")
    for p,sha in expected.items():
        if digest(independent(TRIAL/p,TRIAL))!=sha:raise ValueError(p)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for flag in ("create","stage","full"):parser.add_argument("--"+flag,action="store_true")
    verify(**vars(parser.parse_args()))
