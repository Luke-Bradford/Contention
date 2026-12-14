"""Local review bundle, excluding the test level, inherited game art and engine."""
import json,hashlib
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from seam_project import WORK,SOURCE,UNIFORMS,BUILD,MESH,TEAMS,read,independent,digest,verify
from seam_check import cards,geometry


def bundle():
    verify("Individual")
    geometry()
    trial=WORK/"Individual"/"Trial"
    data=read(BUILD/"report.json")
    files={p:independent(trial/p,trial) for p in MESH.values()}
    for team in TEAMS:
        for row in data[team]["lods"]:
            files["Source/"+row["fbx"]]=independent(BUILD/row["fbx"],BUILD)
    doc=dict(use="Private matching UE 5.8 project only. Apply over the Sleeve study in a closed, disposable copy. "
                 "Replaces just the two skeletal meshes. Preserve paths. See SEAM.md.",
             dependency={"uniforms.zip":digest(UNIFORMS/"uniforms.zip")},
             optional={"outfits.zip":digest(SOURCE/"outfits.zip")},
             models=read(WORK/"Individual/fit.json")["models"],
             files={k:digest(v) for k,v in files.items()})
    out=independent(WORK/"tailoring.zip",WORK)
    temp=independent(WORK/"tailoring.tmp",WORK)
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
