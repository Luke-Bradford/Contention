"""Local review bundle, excluding the test level, inherited game art and engine."""
import json,hashlib
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from drape_project import HERE,WORK,SOURCE,UNIFORMS,BUILD,FILES,TEAMS,read,independent,digest,verify
from drape_check import cards,geometry


def bundle():
    verify("Individual")
    geometry()
    trial=WORK/"Individual"/"Trial"
    data=read(BUILD/"report.json")
    files={p:independent(trial/p,trial) for p in sorted(FILES)}
    files["Source/glove.ush"]=HERE/"glove.ush"
    files["Source/drape.ush"]=HERE/"drape.ush"
    for team in TEAMS:
        for row in data[team]["lods"]:
            files["Source/"+row["fbx"]]=independent(BUILD/row["fbx"],BUILD)
    doc=dict(use="Private matching UE 5.8 project only. Apply over Sleeve and March in a closed, disposable copy. "
                 "Replaces two skeletal meshes and four clothing materials. Preserve paths. See DRAPE.md.",
             dependency={"uniforms.zip":digest(UNIFORMS/"uniforms.zip"),
                         "outfits.zip":digest(SOURCE.parent/"March"/"outfits.zip")},
             models=read(WORK/"Individual/fit.json")["models"],
             files={k:digest(v) for k,v in files.items()})
    out=independent(WORK/"pockets.zip",WORK)
    temp=independent(WORK/"pockets.tmp",WORK)
    with ZipFile(temp,"w") as z:
        for k,v in sorted(files.items()):
            z.writestr(ZipInfo(k),v.read_bytes(),compress_type=ZIP_DEFLATED)
        z.writestr(ZipInfo("manifest.json"),json.dumps(doc,indent=1,sort_keys=True))
    with ZipFile(temp) as z:
        if z.testzip() or set(z.namelist())!=set(files)|{"manifest.json"} or json.loads(z.read("manifest.json"))!=doc:
            raise ValueError("Check archive")
        for k,sha in doc["files"].items():
            if hashlib.sha256(z.read(k)).hexdigest()!=sha:
                raise ValueError(k)
    temp.replace(out)
    print("PASS",out,digest(out))


if __name__=="__main__":
    from gallery import valid
    cards(valid,lambda p:p)
    bundle()
