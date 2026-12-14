"""Local review bundle, excluding the test level, inherited game art and engine."""
import json,hashlib
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from bend_project import HERE,WORK,SOURCE,UNIFORMS,BUILD,FILES,TEAMS,read,independent,digest,verify
from canvas_project import TEXTILE
from bend_check import cards,geometry


def bundle():
    verify("Individual")
    geometry()
    trial=WORK/"Individual"/"Trial"
    data=read(BUILD/"report.json")
    files={p:independent(trial/p,trial) for p in sorted(FILES)}
    files["Source/glove.ush"]=HERE/"glove.ush"
    files["Source/drape.ush"]=HERE/"drape.ush"
    files["Source/cuff.ush"]=HERE/"cuff.ush"
    files["Source/carry.ush"]=HERE/"carry.ush"
    files[TEXTILE]=independent(trial/TEXTILE,trial)
    for name in ("bend.ush","stride.ush","canvas.ush"):
        files["Source/"+name]=HERE/name
    for team in TEAMS:
        for row in data[team]["lods"]:
            files["Source/"+row["fbx"]]=independent(BUILD/row["fbx"],BUILD)
    doc=dict(use="Private matching UE 5.8 project only. Apply over Sleeve and March in a closed, disposable copy. "
                 "Replaces two skeletal meshes and five clothing and bag materials. Preserve paths. See BEND.md.",
             dependency={"uniforms.zip":digest(UNIFORMS/"uniforms.zip"),
                         "outfits.zip":digest(SOURCE.parent/"March"/"outfits.zip")},
             tested_build=read(SOURCE.parent/"Carry"/"Individual/runtime.json")["build"],
             models=read(WORK/"Individual/fit.json")["models"],
             files={k:digest(v) for k,v in files.items()})
    out=independent(WORK/"bend.zip",WORK)
    temp=independent(WORK/"bend.tmp",WORK)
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
