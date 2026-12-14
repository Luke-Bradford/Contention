"""Local review bundle, excluding the test level, inherited game art and engine."""
import json,hashlib
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from sleeve_project import HERE,WORK,BASE,BUILD,MESH,TEAMS,DEST,LEVEL,read,independent,digest
from sleeve_check import cards


def bundle():
    trial=WORK/"Tailored"/"Trial"
    report=read(WORK/"Tailored"/"record.json")
    files={p:independent(trial/p,trial) for p in report["files"] if p!=LEVEL}
    if set(files)!=set(MESH.values())|{DEST+"/M_Cloth_"+team+".uasset" for team in TEAMS}:
        raise ValueError("Inspect trial material paths")
    study=read(BUILD/"report.json")
    for team in TEAMS:
        for lod in study[team]["lods"]:
            files["Source/"+lod["fbx"]]=independent(BUILD/lod["fbx"],BUILD)
    for name in ("sleeve_roles.json","sleeve.ush","fabric.ush"):
        files["Source/"+name]=HERE/name
    doc=dict(use="Two character studies for a closed, disposable copy of the matching UE 5.8 project only. "
                 "Requires the existing soldier rigs, physics, face materials and kit textures. Preserve paths.",
             source="Project Run 15B role-zero characters and private Kit study. See SLEEVE.md.",
             models=report["models"],materials={t:read(HERE/"sleeve_roles.json")[t]["material"] for t in TEAMS},
             dependencies={p:digest(BASE/p) for p in ("data/factions.json",*sorted(MESH.values()))},
             files={k:digest(v) for k,v in files.items()})
    out=independent(WORK/"uniforms.zip",WORK)
    temp=independent(WORK/"uniforms.tmp",WORK)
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
