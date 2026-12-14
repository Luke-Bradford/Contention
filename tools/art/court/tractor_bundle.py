"""Package only the saved tractor assets with their source models for a private engineering check."""
import hashlib,json
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from tractor_slots import material_name,mask_key
from tractor_project import WORK,BUILD,TRIAL,BASE,NAME,ASSET,DEST,MAP,DRESSING,read,digest,independent


def members(data,registry):
    if registry["packages"]!=digest(WORK/"packages.json"):
        raise ValueError("Reopen current packages")
    content=registry["files"]
    required={ASSET}
    chart=mask_key()
    required.update(DEST+"/"+material_name(slot,chart)+".uasset" for slot in ("Glass","Parts","Enamel"))
    required.add(DEST+"/T_"+NAME+"_"+chart+".uasset")
    charts={"Content/Bench/Court/Proof/T_"+k+".uasset" for k in (
        "Concrete034_Color","Metal064_Color","Metal064_NormalDX","Concrete034_NormalDX")}
    if set(content)!=required|charts:
        raise ValueError(("Check registry",set(content)^(required|charts)))
    for k,v in content.items():
        p=independent(TRIAL/k,TRIAL)
        if digest(p)!=v or (k in charts and digest(BASE/k)!=v) or (k in required and data["files"][k]!=v):
            raise ValueError("Changed dependency "+k)
        yield k,p
    for name in (NAME,NAME+"_Detail1",NAME+"_Detail2"):
        for ext in (("json","blend","fbx","png") if name==NAME else ("json","blend","fbx")):
            file=name+"."+ext
            p=independent(BUILD/file,BUILD)
            if digest(p)!=data["sources"][str(p)]:
                raise ValueError("Re-export "+file)
            yield "Source/"+file,p


def bundle():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    report=dict(use="Private UE 5.8 test only. Preserve package paths in an isolated Battle copy. No map included.",
                site=data["site"],mesh=data["mesh"],lods=data["lods"],graph=reg["graph"],
                map_sha256=digest(BASE/MAP),dressing_sha256=digest(BASE/DRESSING),
                sources="Original Contention meshes and wear bakes. Local ambientCG CC0 Concrete034 and Metal064.",
                files={k:digest(f) for k,f in files.items()})
    output=independent(WORK/"farm_tractor.zip",WORK)
    partial=independent(WORK/"farm_tractor.tmp",WORK)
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
    from tractor_check import check
    check(valid)
    bundle()
