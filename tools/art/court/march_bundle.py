"""Local review bundle, excluding the test level, inherited game art and engine."""
import json,hashlib
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from march_project import HERE,WORK,BASE,SOURCE,BUILD,TEAMS,DEST,LEVEL,read,independent,digest,verify
from march_check import cards,check_assets
from march_cast import JOINT


def bundle():
    verify("Individual")
    trial=WORK/"Individual"/"Trial"
    report=read(WORK/"Individual"/"cast.json")
    files={p:independent(trial/p,trial) for p in report["files"] if p!=LEVEL}
    plan=read(BUILD/"outfits.json")
    check_assets(plan)
    names={"M_March_"+team for team in TEAMS}|{"M_Travel"}
    names.update(a[0]["name"] for a in plan["assets"].values())
    names.update("MI_March_"+person["id"].replace("/","_") for people in plan["roster"].values() for person in people.values())
    if set(files)!={DEST+"/"+name+".uasset" for name in names} or report["status"]!="saved":
        raise ValueError("Check package list")
    for levels in plan["assets"].values():
        for r in levels:
            files["Source/"+r["fbx"]]=independent(BUILD/r["fbx"],BUILD)
    for name in ("march.ush","march_wear.ush","march_stage.json"):
        files["Source/"+name]=HERE/name
    doc=dict(use="Review only in a closed, disposable UE 5.8 copy with the paired Sleeve uniforms. "
                 "Preserve paths. Test role zero for each faction. See MARCH.md.",
             dependency={"uniforms.zip":digest(SOURCE/"uniforms.zip")},
             slot="Kit",weather=["damp","soil","dye"],cut=["offset","canvas","fade"],
             bone=JOINT,attach="Snap location, rotation and scale without welding. Collision and decal reception off.",
             roster=plan["roster"],models=plan["assets"],
             materials={r["person"]["id"]:r["mat"] for r in report["actors"]},
             files={k:digest(v) for k,v in files.items()})
    out=independent(WORK/"outfits.zip",WORK)
    temp=independent(WORK/"outfits.tmp",WORK)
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
