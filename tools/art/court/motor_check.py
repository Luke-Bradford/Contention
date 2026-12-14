"""Check the actual Battle body swap alongside preserved camera, scenario and animation metadata."""
import re
from pathlib import Path
import numpy as np
from PIL import Image
from motor_project import WORK,COPY,SOURCE,HERE,BUILD,ASSET,CORE,read,digest,verify
from field_check import signature
from front_check import BAD

VIEWS=("field","quarter","doors","cabin","windscreen","lane","overhead","game40","game90","game150","sun")
ROOT=WORK/"Deployment"
MODES=("Control","Motor")


def shot(pose,control=False):
    mode="Control" if control else "Motor"
    return ROOT/mode/f"{mode}_{VIEWS.index(pose)+1:02}_{pose}.png"


def validate_model():
    verify(mode="Motor")
    plan=read(BUILD/"body.json")
    report=read(WORK/"body.json")
    if (signature(WORK,"","body")!=digest(WORK/"body.json") or report["body"]!=digest(COPY/ASSET) or
        report["build"]!=digest(BUILD/"body.json") or report["importer"]!=digest(HERE/"motor_import.py")):
        raise ValueError("Stale transport build")
    for k,sha in plan["files"].items():
        if digest(Path(k))!=sha:
            raise ValueError(k)
    for k,sha in report["files"].items():
        if digest(COPY/k)!=sha:
            raise ValueError(k)
    orig,body=report["original"],report["after"]
    if (not orig["anchors"] or orig["anchors"]!=body["anchors"] or
        "/M_RoadFilm_"+report["importer"][:10]+"." not in body["mats"][0] or
        "M_TransportInterior." not in body["mats"][1] or "M_TransportGlazing." not in body["mats"][2] or
        len(plan["lods"])!=3 or len(body["lods"])!=3):
        raise ValueError("Check vehicle layout")
    for i,l in enumerate(plan["lods"]):
        if (len(l["panes"])!=8 or l["rolling"]<1000 or body["slots"]!=l["slots"] or
            body["lods"][i]!=dict(tris=l["tris"],uv=5,sections=3,mapping=[0,1,2]) or
            orig["lods"][i]["tris"]!=l["shell"]+(32 if i==0 else 16)):
            raise ValueError("Check imported LOD "+str(i))
    return report


def camera(p,ref,actual):
    for k in ("eye_sim_m","eye_world_cm","eye_z_m","roll_deg","pitch_deg","yaw_deg","fov_h_deg","ev100"):
        np.testing.assert_allclose(actual[k],ref[k],rtol=0,atol=.003)
    expected=dict(light_preset="lowsun" if p=="sun" else "overcast",output_size=[1920,1080],
                  screen_percentage=100,scalability_level=3,dynamic_resolution_mode=0,frozen=not p.startswith("game"))
    if any(actual[k]!=v for k,v in expected.items()) or abs(actual["ev100"]-(12.21 if p=="sun" else 11.45))>.01:
        raise ValueError(p)
    if p.startswith("game"):
        h=int(p[4:])
        np.testing.assert_allclose([actual["eye_z_m"],actual["pitch_deg"],actual["fov_h_deg"]],
            [h+.36468,{40:-42.1778,90:-50,150:-52.7817}[h],50],rtol=0,atol=.01)


def check_log(log):
    if (re.search(BAD,log) or "Battle view done:" not in log or "LogExit: Exiting." not in log or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log or
        "Battle view: vehicle adc_ltv drawn with its hull" not in log or
        log.count("taken with size: 1920 x 1080")!=len(VIEWS) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(VIEWS)):
        raise ValueError("Unexpected Battle capture")
    return re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",log)


def check(valid):
    from motor_detail import check as detail
    validate_model()
    detail(valid)
    settings=[]
    for mode,model in zip(MODES,(SOURCE,COPY)):
        root=ROOT/mode
        if (read(root/"files.json")!={k:digest((model if k==ASSET else COPY)/k) for k in (*CORE[1:],ASSET)} or
            signature(ROOT,mode,"script")!=digest(HERE/"motor.ps1")):
            raise ValueError("Recapture "+mode)
        settings.append(check_log((root/(mode+".log")).read_text(encoding="utf-8-sig")))
        for p in VIEWS:
            meta=root/(p+".json")
            image=shot(p,mode=="Control")
            valid(image,(1920,1080))
            if (image.stat().st_mtime_ns<meta.stat().st_mtime_ns or
                mode=="Motor" and meta.stat().st_mtime_ns<(WORK/"body.json").stat().st_mtime_ns):
                raise ValueError("Stale "+p)
            camera(p,read(ROOT/"Control"/(p+".json")),read(meta))
    if settings[0]!=settings[1] or len(settings[0])!=3:
        raise ValueError("Lighting mismatch")
    for p in VIEWS:
        def pixels(control):
            with Image.open(shot(p,control)) as f:
                return np.asarray(f.convert("RGB"),dtype=np.int16)
        delta=np.max(abs(pixels(True)-pixels(False)),axis=2)>22
        print(p,int(delta.sum()),"changed pixels")
        if p in ("doors","quarter","cabin","windscreen") and delta.sum()<12000:
            raise ValueError("Inspect glass "+p)
        if p.startswith("game"):
            # Full-frame game views. The deployed car and shadow occupy a small
            # central area. A shift in terrain, exposure or deployment is a poor A/B.
            inside=delta[380:650,825:1140].sum()
            outside=delta.sum()-inside
            if inside<100 or outside>max(50,inside*.02):
                raise ValueError("Check field or vehicle in "+p)
    print("PASS",len(VIEWS),"paired Battle views")


if __name__=="__main__":
    from gallery import valid
    check(valid)
