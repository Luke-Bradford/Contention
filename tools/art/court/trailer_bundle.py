"""Package only the saved trailer assets with their source models for a private engineering check."""
import hashlib,json
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from trailer_project import WORK,BUILD,TRIAL,BASE,NAMES,FILES,DEST,MAP,DRESSING,read,digest,independent


def members(data,registry):
    if registry["packages"]!=digest(WORK/"packages.json"):
        raise ValueError("Reopen current packages")
    content=registry["files"]
    required={*FILES}
    for name in NAMES:
        required.update(DEST+"/M_"+name+"_"+slot+".uasset" for slot in ("Boards","Parts","Enamel"))
        chart=digest(BUILD/(name+".png"))[:10]
        required.add(DEST+"/T_"+name+"_"+chart+".uasset")
    charts={"Content/Bench/Court/Proof/T_"+k+".uasset" for k in (
        "Concrete034_Color","Metal064_Color","Metal064_NormalDX","Wood099_Color","Wood099_NormalDX")}
    if set(content)!=required|charts:
        raise ValueError(("Check registry",set(content)^(required|charts)))
    for k,v in content.items():
        p=independent(TRIAL/k,TRIAL)
        if digest(p)!=v or (k in charts and digest(BASE/k)!=v) or (k in required and data["files"][k]!=v):
            raise ValueError("Changed dependency "+k)
        yield k,p
    for name in NAMES:
        for ext in ("json","blend","fbx","png"):
            file=name+"."+ext
            p=independent(BUILD/file,BUILD)
            if digest(p)!=data["sources"][str(p)]:
                raise ValueError("Re-export "+file)
            yield "Source/"+file,p


def bundle():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    report=dict(use="Private UE 5.8 test only. Preserve package paths in an isolated Battle copy. No map included.",
                sites=data["sites"],meshes=data["models"],graph=reg["graph"],
                map_sha256=digest(BASE/MAP),dressing_sha256=digest(BASE/DRESSING),
                sources="Original Contention meshes and wear bakes. Local ambientCG CC0 Concrete034, Metal064 and Wood099.",
                files={k:digest(f) for k,f in files.items()})
    output=independent(WORK/"yard_trailers.zip",WORK)
    partial=independent(WORK/"yard_trailers.tmp",WORK)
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
    from trailer_check import check
    check(valid)
    bundle()
