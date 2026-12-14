"""Package only the saved farmyard assets with their source models for a private engineering check."""
import hashlib,json
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from apron_project import WORK,BUILD,TRIAL,BASE,GROUND,SPARE,TYRE,DEST,MAP,DRESSING,read,digest,independent
from apron_kit import PHASE


def members(data,registry):
    if registry["packages"]!=digest(WORK/"packages.json"):
        raise ValueError("Reopen current packages")
    content=registry["files"]
    required={SPARE,DEST+"/"+GROUND+".uasset"}
    required.update(DEST+"/M_Apron_"+slot+"_"+data["suffix"]+".uasset" for slot in ("Silt","Stubble","Tyre","Wheel"))
    for chart in ("FarmNormal","FarmMix","Bead"):
        required.add(DEST+"/T_"+chart+"_"+digest(BUILD/(chart+".png"))[:10]+".uasset")
    charts={"Content/Bench/"+folder+"/T_"+scan+"_"+kind+".uasset"
            for folder,scan in (("Field/Allotment","Ground106"),("Court/Works","Gravel043"),("Court/Proof","Metal064"))
            for kind in ("Color","NormalDX")}
    if set(content)!=required|charts:
        raise ValueError(("Check registry",set(content)^(required|charts)))
    for k,v in content.items():
        p=independent(TRIAL/k,TRIAL)
        if digest(p)!=v or (k in charts and digest(BASE/k)!=v) or (k in required and data["files"][k]!=v):
            raise ValueError("Changed dependency "+k)
        yield k,p
    stems=[name+"."+ext for name in (GROUND,TYRE) for ext in ("json","blend","fbx")]
    for file in stems+["FarmNormal.png","FarmMix.png","Bead.png","field.json"]:
        p=independent(BUILD/file,BUILD)
        if digest(p)!=data["sources"][str(p)]:
            raise ValueError("Re-export "+file)
        yield "Source/"+file,p


def bundle():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    report=dict(use="Private UE 5.8 test only. Preserve package paths in an isolated Battle copy. No map included.",
                ground=data["ground"],wheel=data["wheel"],graph=reg["graph"],
                rim_phase=list(PHASE),ground_actor="Use sim metres, negative UE Y. No collision. Receives decals off.",
                map_sha256=digest(BASE/MAP),dressing_sha256=digest(BASE/DRESSING),
                sources="Original Contention meshes and wear bakes. Local ambientCG CC0 Ground106, Gravel043 and Metal064.",
                files={k:digest(f) for k,f in files.items()})
    output=independent(WORK/"farm_apron.zip",WORK)
    partial=independent(WORK/"farm_apron.tmp",WORK)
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
    from apron_check import check
    check(valid)
    bundle()
