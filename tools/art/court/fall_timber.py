"""Validate the private Timber project before a proxy run."""
from pathlib import Path
from fall_project import FIELD,WORK,BASE,TRIAL,GABLE,SITES,read,digest,independent
from verge_project import check_files

TEST=FIELD/"Fall/Timber"
COPY=TEST/"Trial"


def verify(phase):
    check_files(BASE,TEST,{GABLE},"Content/Bench/Field/Timber",False)
    if read(TEST/"runtime.json")!=read(WORK/"runtime.json"):
        raise ValueError("Different runtime")
    if any((COPY/"Content/Bench/Field/Timber").rglob("*.uasset")):
        raise ValueError("Unverified scratch material or mesh")
    for name in SITES[1:]:
        if (COPY/GABLE).with_name(name+".uasset").exists():
            raise ValueError("Unexpected state in intact trial")
    if phase!="Pair":
        data=read(TEST/"paired.json")
        for path,want in data["inputs"].items():
            if digest(Path(path))!=want:
                raise ValueError(path)
        if digest(independent(COPY/GABLE,COPY))!=data["sha256"]:
            raise ValueError("House changed")
    print("PASS Timber "+phase)


def compare():
    """Match all six cameras with the ordinary Nanite import in the private project."""
    import re
    from fall_check import BAD,POSES,HERE,signature,run,camera,changed,frame
    from gallery import valid
    run("Models")
    record=TEST/"paired.json"
    for kind in ("Pair","Reopen"):
        contents=(TEST/(kind+".log")).read_text(encoding="utf-8-sig")
        issues=[line for line in contents.splitlines() if re.search(BAD,line)]
        if kind=="Pair":
            # The import produced the two documented shading warnings both
            # before and after attachment. Keep them visible in diagnostics.
            for line in issues.copy():
                if re.search(r"LogStaticMesh: Display: SM_village_house_4 has (degenerate tangent bases|some nearly zero bi-normals)",line):
                    print("Unresolved shading warning",line)
                    issues.remove(line)
        if "Verified Timber "+kind not in contents or issues:
            raise ValueError("Recheck mesh "+kind)
    folder=TEST/"Timber"
    log=(folder/"Timber.log").read_text(encoding="utf-8-sig")
    keys=POSES[:6]
    if (signature(TEST,"Timber","script")!=digest(HERE/"fall_timber.ps1") or re.search(BAD,log)
        or "Battle view done:" not in log or "LogExit: Exiting." not in log
        or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log
        or "Map view: building village_house_4 (house_rendered, 2 floors, state 0): run-20 model" not in log
        or log.count("taken with size: 1920 x 1080")!=len(keys)
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(keys)):
        raise ValueError("Check Timber run")
    hashes=read(WORK/"Models/files.json")
    hashes[GABLE]=read(record)["sha256"]
    if read(folder/"files.json")!=hashes or hashes!={k:digest(COPY/k) for k in hashes}:
        raise ValueError("Different map or game settings")
    for key in keys:
        a=frame(key,False,TEST,"Timber",keys)
        b=frame(key,False,WORK,"Models",POSES)
        meta=folder/(key+".json")
        camera(key.split("_")[1],read(meta),read(b.parent/meta.name))
        if not a.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=record.stat().st_mtime_ns:
            raise ValueError("Stale photo")
        for p in (a,b):
            valid(p,(1920,1080))
        print(key,changed(a,b),"pixels above 22")


if __name__=="__main__":
    import sys
    verify(sys.argv[1])
    if sys.argv[1]=="Compare":
        compare()
