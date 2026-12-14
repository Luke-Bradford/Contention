"""Deliver just the two materials and their saved dependencies with the source masks."""
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
import hashlib,json
from farmwall_check import check,packages
from farmwall_project import WORK,BASE,BUILD,SLOTS,digest,independent,read


def bundle():
    files=packages()
    for k in ("Stone.png","Relief.png"):
        files["Source/"+k]=independent(BUILD/k,BUILD)
    reg=read(WORK/"registry.json")
    report=dict(use="Closed disposable 5.8 farm project only. Preserve package paths. Verify existing dependencies first.",
                references=reg["graph"],original={k:digest(BASE/k) for k in sorted(SLOTS)},
                sources="Procedural stone, lime and relief. Inherited dressing textures. No gameplay geometry or map.",
                files={k:digest(f) for k,f in files.items()})
    output=independent(WORK/"farm_wall.zip",WORK)
    partial=independent(WORK/"farm_wall.tmp",WORK)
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
    check(valid)
    bundle()
