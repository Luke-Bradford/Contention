"""Package only the saved barn material and dependencies for a private engineering check."""
import hashlib,json
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from boards_project import WORK,TRIAL,BASE,SLOT,BARN,digest,read,independent


def members(data,registry):
    if registry["packages"]!=digest(WORK/"packages.json"):
        raise ValueError("Reopen current timber")
    textures={"Content/Environment/Buildings/Textures/T_B_"+n+".uasset"
              for n in ("TimberBoard_BC","TimberBoard_ORM","TimberBoard_N","farm_barn_Age","farm_barn_Age2")}
    textures.add("Content/Bench/Court/Proof/T_Wood098_Color.uasset")
    parent="Content/"+data["parent"].split(".")[0][6:]+".uasset"
    required=textures|{SLOT,parent}
    if set(registry["files"])!=required:
        raise ValueError(("Review board dependencies",set(registry["files"])^required))
    for k,sha in registry["files"].items():
        p=independent(TRIAL/k,TRIAL)
        if digest(p)!=sha or (digest(BASE/k) if k in textures else data["files"][k])!=sha:
            raise ValueError("Recheck "+k)
        yield k,p


def bundle():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    report=dict(use="Private UE 5.8 test. Preserve package paths in an isolated Battle copy. No map included.",
                original_instance=digest(BASE/SLOT),original_model=digest(BASE/BARN),graph=reg["graph"],
                sources="Run 20 barn and ageing textures plus local ambientCG CC0 Wood098.",
                files={k:digest(f) for k,f in files.items()})
    output=independent(WORK/"barn_boards.zip",WORK)
    partial=independent(WORK/"barn_boards.tmp",WORK)
    with ZipFile(partial,"w") as dest:
        for k in sorted(files):
            dest.writestr(ZipInfo(k),files[k].read_bytes(),compress_type=ZIP_DEFLATED)
        dest.writestr(ZipInfo("manifest.json"),json.dumps(report,indent=1,sort_keys=True).encode())
    with ZipFile(partial) as source:
        if (source.testzip() or set(source.namelist())!=set(files)|{"manifest.json"}
            or json.loads(source.read("manifest.json"))!=report):
            raise ValueError("Check archive")
        for k,v in report["files"].items():
            if hashlib.sha256(source.read(k)).hexdigest()!=v:
                raise ValueError("Mismatch "+k)
    partial.replace(output)
    print("PASS",output,digest(output),len(reg["files"]),"Unreal packages")


if __name__=="__main__":
    from gallery import valid
    from boards_check import check
    check(valid)
    bundle()
