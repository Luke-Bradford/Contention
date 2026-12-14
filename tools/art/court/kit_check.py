"""Validate captures of an ADC character on the review pad and in the running slice."""
from pathlib import Path
import re
import numpy as np
from PIL import Image

from field_snapshot import CORE,FIELD,digest
from field_check import read,signature
from home_check import check_camera
from verge_check import ERROR
from kit_project import ASSET,BUILD,COPY,DEST,NAME,SOURCE,WORK,verify
from pack_choices import choose,KEYS

POSES=("back","quarter","profile","front","close","row","kneel","prone","walk","walkB",
       "run","backSun","quarterSun","game40","game150")
DEPLOY=("centre","group","pack","side","patrol","field","game40","game150")
HERE=Path(__file__).resolve().parent
MAT="M_ADCWornCloth"


def shot(root,key,control=False,deploy=False):
    stage="Control" if control else "Kit"
    poses=DEPLOY if deploy else POSES
    folder=root/"Kit"/("Deployment" if deploy else "")/stage
    return folder/f"{stage}_{poses.index(key)+1:02}_{key}.png"


def binding(original,current):
    model="/Game/Units/Soldiers/"+NAME
    base="/Game/Bench/Field/Kit/"+MAT
    new=dict(original,slots=dict(original["slots"],Kit=base+"."+MAT))
    if (original["mesh"]!=model+"."+NAME or original["lods"]!=3
        or set(original["slots"])!={"Face","Kit"} or current!=new or current==original
        or original["slots"]["Kit"]!="/Game/Units/Materials/MI_SoldierKit_adc.MI_SoldierKit_adc"):
        raise ValueError("Check skeleton, physics, face or fabric")


def bindings():
    record=read(BUILD/"kit.json")
    report=read(BUILD/"readback.json")
    signed=read(WORK/"sources.json")
    required={COPY/ASSET,COPY/DEST/(MAT+".uasset"),WORK/"bindings.json",WORK/"original.json",
              BUILD/"readback.json",BUILD/"kit.json",BUILD/(NAME+".blend"),SOURCE/"work/adc_0.blend",
              *(HERE/(name+".py") for name in ("export_kit","kit_cloth","kit_readback","import_kit")),
              *(BUILD/row["fbx"] for row in record["lods"])}
    if (not all(str(path) in signed for path in required)
        or not report["inputs"].items()<=signed.items()
        or report["contacts"]!=[70,11,4] or record["bones"]!=53 or record["mesh"]!=NAME
        or record["source"]!=signed[str(SOURCE/"work/adc_0.blend")]
        or [r["triangles"] for r in record["lods"]]!=[28254,5403,1500]):
        raise ValueError("Check character export or fit")
    for path,sha in signed.items():
        if digest(Path(path))!=sha:
            raise ValueError("Character source has changed "+path)
    binding(read(WORK/"original.json"),read(WORK/"bindings.json"))
    log=(WORK/"Import.log").read_text(errors="replace")
    if re.search(ERROR,log) or "Imported ADC field kit" not in log:
        raise ValueError("Inspect character import")


def cameras(a,b,key,deploy):
    if not key.startswith("game"):
        check_camera(a,b,key)
        return
    # Same renderer settings as locked close cameras. CameraGame moves freely.
    if a["frozen"] or b["frozen"]:
        raise ValueError("Game camera locked")
    check_camera(dict(a,frozen=True),dict(b,frozen=True),key)
    h=int(key[4:])
    expected=[50,-85 if deploy else 54,{40:-42.1778,150:-52.7817}[h],h+(.24824 if deploy else 0)]
    actual=[a[k] for k in ("fov_h_deg","yaw_deg","pitch_deg","eye_z_m")]
    np.testing.assert_allclose(actual,expected,atol=.003,rtol=0)


def changed(a,b,box):
    x,y,r,t=box
    delta=np.abs(a[y:t,x:r].astype(np.int16)-b[y:t,x:r])
    return round(float((delta.max(axis=2)>16).mean()),5)


def pack(a,b):
    centre=changed(a,b,(632,417,947,785))
    outside=max(changed(a,b,box) for box in [(258,440,520,780),(1370,320,1630,805)])
    if centre<.25 or outside>.025:
        raise ValueError("Check the bag and background "+str((centre,outside)))
    return centre,outside


def step(a,b):
    motion=changed(a,b,(655,200,1300,1020))
    if motion<.06:
        raise ValueError("No second stride")
    return motion


def pack_study(root,valid):
    folder=root/"Kit/Packs"
    report=read(folder/"choices.json")
    must=[folder/name for name in ("mixed.png","repeat.png","Packs.blend")]
    must.extend(HERE/file for file in ("pack_render.py","pack_choices.py","kit_cloth.py","variation.py"))
    if report["group"]!=choose(KEYS) or any(str(path) not in report["files"] for path in must):
        raise ValueError("Check clothing choices")
    for path,sha in report["files"].items():
        if digest(Path(path))!=sha:
            raise ValueError("Rebuild pack study "+path)
    if valid:
        for path in must[:2]:
            valid(path,(1920,1080))


def session(root,stage,deploy,mesh,build):
    key="kit_deploy" if deploy else "kit"
    folder=root/("Deployment" if deploy else "")/stage
    log=(folder/(stage+".log")).read_text(errors="replace")
    if (re.search(ERROR,log) or signature(folder,"","script")!=digest(HERE/(key+".ps1"))
        or log.count("taken with size: 1920 x 1080")!=len(DEPLOY if deploy else POSES)
        or any(f"faction {f} drawn with 4 soldier model variant(s)" not in log for f in ("adc","edp"))):
        raise ValueError("Check runtime and captures "+str(folder))
    if deploy:
        files={k:build[k][0] for k in CORE[1:]}
        files[ASSET]=mesh
        if (files!=read(folder/"files.json") or "Battle started on greybox_01, scenario slice (seed 1," not in log
            or "look-dev lineup" in log or "Battle view done:" not in log or "Contention.SoldierTint 0" in log):
            raise ValueError("Inspect the slice "+stage)
    elif (signature(folder,"","mesh")!=mesh or signature(folder,"","runtime")!=build[CORE[3]][0]
          or "look-dev lineup of 24 models at (0, 0)" not in log
          or re.findall(r"s: Contention\.LookDevPose (\w+)",log)!=["Idle","Kneel","Prone","Walk","Run","Idle"]):
        raise ValueError("Inspect the character pad "+stage)
    return folder


def check(root=FIELD,valid=None):
    verify()
    bindings()
    pack_study(root,valid)
    build=read(WORK/"copy.json")
    original=build[ASSET][0]
    current=digest(COPY/ASSET)
    if original==current or read(WORK/"runtime.json")["signatures"][CORE[3]]!=build[CORE[3]][0]:
        raise ValueError("Unexpected build or duplicate package")
    report={}
    for deploy,poses in [(False,POSES),(True,DEPLOY)]:
        folders=[session(root/"Kit",stage,deploy,mesh,build)
                 for stage,mesh in [("Control",original),("Kit",current)]]
        for key in poses:
            a,b=[read(folder/(key+".json")) for folder in folders]
            cameras(a,b,key,deploy)
            if key.endswith("Sun"):
                base=read(folders[1]/(key[:-3]+".json"))
                check_camera(dict(base,light_preset="lowsun",ev100=12.45),b,key)
            pair=[]
            for control in (True,False):
                path=shot(root,key,control,deploy)
                if not control and path.stat().st_mtime_ns<(WORK/"sources.json").stat().st_mtime_ns:
                    raise ValueError("Stale capture "+key)
                if valid:
                    valid(path,(1920,1080))
                with Image.open(path) as img:
                    pair.append(np.asarray(img.convert("RGB")))
            if deploy:
                report["map_"+key]=changed(*pair,(600,230,1320,930))
            elif key in ("back","backSun"):
                report[key]=pack(*pair)
            elif key=="walk":
                starts=pair
            elif key=="walkB":
                for folder,first,last in zip(folders,starts,pair):
                    check_camera(read(folder/"walk.json"),read(folder/"walkB.json"),key)
                    report["step_"+folder.name]=step(first,last)
    if (min(report["map_"+k] for k in ("group","side","pack"))<.045 or report["map_centre"]>.025):
        raise ValueError("Check pack selection by character on the map "+str(report))
    print("PASS matched character cameras",report)
    return report


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
