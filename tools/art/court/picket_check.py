"""Validate the model, renderer inputs and both Battle runs before publishing."""
import re
from pathlib import Path
import numpy as np
from PIL import Image
from field_check import signature
from front_check import BAD
from picket_project import WORK,BUILD,MODES,FILES,CORE,NAMES,HERE,digest,verify,read
from picket_form import select
from shed_kit import HASH

POSES=("game40","game90","game150","corner","street","gate","timber","join","reverse",
       "lane","west","yard","cornerSun","gateSun","game40Sun")
REPEAT=("game40","corner","timber","join")


def shot(p,control=False,repeat=False):
    k="Repeat" if repeat else "Control" if control else "Timber"
    return WORK/k/f"{k}_{(REPEAT if repeat else POSES).index(p)+1:02}_{p}.png"


def camera(p,ref,actual):
    for key in ("eye_sim_m","eye_world_cm","eye_z_m","roll_deg","pitch_deg","yaw_deg","fov_h_deg","ev100"):
        np.testing.assert_allclose(actual[key],ref[key],rtol=0,atol=.003)
    game=p.startswith("game")
    sun=p.endswith("Sun")
    if (actual["output_size"]!=[1920,1080] or actual["screen_percentage"]!=100
        or actual["dynamic_resolution_mode"]!=0 or actual["scalability_level"]!=2 or actual["frozen"]==game or
        actual["light_preset"]!=("lowsun" if sun else "overcast") or abs(actual["ev100"]-(12.2 if sun else 11.86))>.01):
        raise ValueError("Check camera "+p)
    if game:
        h=int(p.removeprefix("game").removesuffix("Sun"))
        # Height is set over the target at the shop. At 150 m the eye itself
        # is over slightly higher ground, so its local clearance is 149.639 m.
        np.testing.assert_allclose([actual["eye_z_m"],actual["height_above_ground_m"],actual["pitch_deg"],
            actual["fov_h_deg"],actual["yaw_deg"]],[h+.1,149.639 if h==150 else h,
            {40:-42.1778,90:-50,150:-52.7817}[h],50,36],atol=.01,rtol=0)


def model():
    report=read(WORK/"Timber/packages.json")
    plan=read(BUILD/"models.json")
    if (signature(WORK,"Timber","packages")!=digest(WORK/"Timber/packages.json") or
        report["build"]!=digest(BUILD/"models.json") or report["importer"]!=digest(HERE/"picket_import.py") or
        report["hash"]!=list(HASH) or plan["names"]!=list(NAMES) or len(plan["rows"])!=4 or len(report["panels"])!=4):
        raise ValueError("Stale fence build")
    for f,sha in plan["files"].items():
        if digest(Path(f))!=sha:
            raise ValueError(f)
    for pair,row,name in zip(plan["rows"],report["panels"],NAMES):
        codes=[[.16,1.],[.325,0.],[.38,0.],[.5,0.]]
        if (row["channels"]!=[[[0.,1.],*codes],codes] or row["name"]!=name or len(pair)!=2 or
            row["lods"]!=[dict(tris=item["tris"],uv=4,sections=1,slot=0)
            for item in pair] or not row["nanite"] or row["mats"]!=["/Game/Bench/Field/Picket/M_Oak.M_Oak"] or
            pair[0]["tris"]<=pair[1]["tris"] or any(digest(BUILD/d["file"])!=d["sha"] for d in pair)):
            raise ValueError("Check "+name)
        np.testing.assert_allclose(row["bounds"],[[-100,-6.15,-9.3],[100,6.15,121.2]],atol=.001,rtol=0)
    trial=WORK/"Timber/Trial"
    seed=read(trial/CORE[5])["seed"]
    groups={f["id"]:select(f["id"],seed) for f in read(trial/CORE[4])["features"] if f["type"]=="fence"}
    if groups!=plan["groups"] or set(groups.values())!=set(range(4)) or len(groups)!=16:
        raise ValueError("Check plot identities")


def check_log(k,poses):
    trial=WORK/("Timber" if k=="Repeat" else k)/"Trial"
    root=WORK/k
    text=(root/(k+".log")).read_text(encoding="utf-8-sig")
    daylight=read(HERE/"daylight.json")
    rig=["overcast"]+[daylight[s]+" "+daylight["Village"][s] for s in (("cloud",) if k=="Repeat" else ("cloud","sun"))]
    if (read(root/"files.json")!={p:digest(trial/p) for p in (*CORE[1:],FILES[0])} or
        signature(WORK,k,"script")!=digest(HERE/"picket.ps1") or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",text)!=rig or
        re.search(BAD,text) or "Battle view done:" not in text or "LogExit: Exiting." not in text or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in text or
        "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey), 197 fence panels" not in text or
        text.count("taken with size: 1920 x 1080")!=len(poses) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",text)!=list(poses)):
        raise ValueError("Check "+k+" input or log")
    print(k,"panels loaded",sorted(set(re.findall(r"SM_prop_fence_garden_(\d+)",text))))


def delta(p,repeat=False):
    def rgb(path):
        with Image.open(path) as f:
            return np.asarray(f.convert("RGB"),dtype=np.int16)
    return np.max(abs(rgb(shot(p))-rgb(shot(p,not repeat,repeat))),axis=2)>22


def finish_probes():
    # Fixed native-pixel regions. Catch UV inversion, missing Nanite streams,
    # uniformly painted rails and any new material affecting the grocer.
    def patches(p,boxes):
        def probe(f):
            with Image.open(f) as im:
                return np.array([np.asarray(im.crop(b).convert("RGB")).mean(axis=(0,1)) for b in boxes])
        installed=probe(shot(p,True))
        revised=probe(shot(p))
        np.testing.assert_allclose(revised,probe(shot(p,repeat=True)),atol=4,rtol=0)
        return installed,revised
    a,b=patches("corner",[(624,826,638,884),(1760,798,1901,893),(700,385,1040,611)])
    np.testing.assert_allclose(a[2],b[2],atol=3,rtol=0)
    if b[0,0]-b[0,1]<14 or b[1,1]-b[1,0]<12:
        raise ValueError("Inspect the two runs either side of the entrance")
    _,b=patches("timber",[(1044,182,1083,190),(629,370,662,430),(545,455,562,638)])
    if b[0].mean()>80 or b[1].mean()-b[2].mean()<20:
        raise ValueError("Inspect the post cap and adjacent replacement board")


def check(valid):
    for mode in MODES:
        verify(mode)
    model()
    for k in (*MODES,"Repeat"):
        poses=REPEAT if k=="Repeat" else POSES
        check_log(k,poses)
        for p in poses:
            meta=WORK/k/(p+".json")
            file=shot(p,k=="Control",k=="Repeat")
            valid(file,(1920,1080))
            camera(p,read(WORK/"Control"/(p+".json")),read(meta))
            if (file.stat().st_mtime_ns<meta.stat().st_mtime_ns or
                k!="Control" and meta.stat().st_mtime_ns<(WORK/"Timber/packages.json").stat().st_mtime_ns):
                raise ValueError("Stale "+str(file))
    finish_probes()
    for p in POSES:
        changed=int(delta(p).sum())
        # The overcast view is framed entirely inside the open gate. The low
        # sun casts shadows through that same gap. Keep both as separate tests.
        if p=="gate":
            if changed>50:
                raise ValueError("Unrelated change at the entrance")
        elif changed<150 or (p in ("timber","join","corner") and changed<10000):
            raise ValueError("Inspect "+p)
        counts=[p,changed]
        if p in REPEAT:
            again=int(delta(p,True).sum())
            counts+=["repeat",again]
            if again>max(500,.05*changed):
                raise ValueError("Check reload "+str(counts))
        print(*counts)
    print("PASS 15 paired Battle views and four reloads")


if __name__=="__main__":
    from gallery import valid
    check(valid)
