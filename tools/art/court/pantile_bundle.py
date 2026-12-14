"""Check registered dependencies and package four alternative roofs outside Content."""
import hashlib,json
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from pantile_project import WORK,TRIAL,BASE,BUILD,DEPOT,STATES,BARN,TIMBER,digest,read,independent
from pantile_kit import SITES,C,S,CREST
from pantile_uv import survey


def content(path):
    if not path.startswith("/Game/"):
        raise ValueError(path)
    return "Content/"+path.split(".")[0][6:]+".uasset"


def members(data,registry):
    textures={"/Game/Bench/Court/Proof/T_Concrete034_"+s for s in ("Color","NormalDX")}
    textures.add("/Game/Bench/Field/Pantile/T_ClayWear_"+digest(BUILD/"ClayWear.png")[:10])
    yield from verified(data,registry,WORK,BASE,TRIAL,BUILD,DEPOT,textures)
    yield "Source/ClayWear.png",independent(BUILD/"ClayWear.png",BUILD)


def verified(data,registry,work,base,trial,build,depot,textures):
    if (registry["packages"]!=digest(work/"packages.json") or
            registry["metrics"]!={k:v for k,v in data["states"]["Laid"].items() if k!="sha"}):
        raise ValueError("Reopen intact barn")
    root=data["material"].split(".")[0]
    slots={k.split(".")[0] for k in data["states"]["Laid"]["slots"].values()}
    graph={"/Game/"+BARN[8:-7]:sorted(slots),root:sorted(textures)}
    all_files={content(k) for k in slots|textures}|{BARN}
    if (registry["graph"]!=graph or set(registry["files"])!=all_files or
            TIMBER not in all_files or len(all_files)!=9+len(textures)):
        raise ValueError(("Review dependencies",registry["graph"]))
    for k,sha in registry["files"].items():
        p=independent(trial/k,trial)
        want=data["states"]["Laid"]["sha"] if k==BARN else (
            data["files"][k] if k in data["files"] else digest(base/k))
        if digest(p)!=sha or want!=sha:
            raise ValueError("Recheck "+k)
    for k in textures|{root}:
        yield content(k),independent(trial/content(k),trial)
    for state in STATES:
        mesh=independent(depot/(state+".uasset"),depot)
        if digest(mesh)!=data["states"][state]["sha"]:
            raise ValueError("Recheck "+state)
        yield "States/"+state+"/"+BARN,mesh
        for lod in range(3):
            file=state+str(lod)+".glb"
            yield "Source/"+file,independent(build/file,build)

def bundle():
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    source=read(BUILD/"report.json")
    report=dict(use=("Private UE 5.8. In a closed isolated Boards copy verify prerequisites then copy Content "
                    "and overlay the Content folder of one state only. Keep the original game paths. "
                    "No map, cooked data, gameplay transitions or studio vents included."),
                original_model=digest(BASE/BARN),graph=reg["graph"],
                required={k:v for k,v in reg["files"].items() if k not in files and k!=BARN},
                coordinates="North slope only. Row zero at ridge, column zero at west. Map metres east, north, height.",
                positions={k:[221+x,370+s*C,.1+CREST-s*S] for k,(x,s,a,b) in SITES.items()},
                source_uv_audit=survey(),
                states=source["states"],tiles=source["tiles"],sources="Run 20 barn and local ambientCG CC0 Concrete034.",
                files={k:digest(f) for k,f in files.items()})
    save(WORK,files,report)


def save(work,files,report):
    output=independent(work/"barn_roof.zip",work)
    partial=independent(work/"barn_roof.tmp",work)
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
    print("PASS",output,digest(output),len(files),"members plus manifest")


if __name__=="__main__":
    from gallery import valid
    from pantile_check import check
    check(valid)
    bundle()
