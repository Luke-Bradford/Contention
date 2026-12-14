"""Check each switch, camera and paired frame for the Brodek damage trial."""
import re
import numpy as np
from PIL import Image
from fall_project import HERE,TRIAL,GABLE,WORK,PACKAGES,SITES,read,digest,verify
from fall_family import family
from frontage_project import HIP
from rose_battle import match,frame,signature,BAD,CORE

STEPS=dict(whole=0,light=1,open=2,partial=3,ruin=4,back=2,reset=-1)
EYES={"game150":(442.82742,538.96729,150.1),"game90":(473.90387,516.38892,90.1),
      "game40":(499.28333,497.94968,40.1),"street":(513.5,477.7,1.64,2,25.8,64),
      "corner":(519.65,483.95,6.43,-12.2,44.5,66)}
POSES=tuple(stage+"_"+view for stage in STEPS for view in (*EYES,"game40Sun")
            if view!="game40Sun" or stage not in ("back","reset"))


def switched(logs,models):
    parts=re.split(r"-ContentionAt [\d.]+ s: Contention.BuildingState (\d+ -?\d+)\r?\n",logs)
    if parts[1::2]!=["7 "+str(n) for n in STEPS.values()]:
        raise ValueError("Wrong schedule or building")
    mark=r"Map view: building village_house_4 \(house_rendered, 2 floors, state (\d)\): ([^\r\n]+)"
    if re.findall(mark,parts[0])!=[("0","run-20 model")]:
        raise ValueError("Wrong starting house")
    for (stage,state),step in zip(STEPS.items(),parts[2::2],strict=True):
        events=re.findall(mark,step)
        n=max(state,0)
        if n and models:
            label="authored model "+SITES[n]
        elif n>=2:
            label="0 windows, 0 entrances, 0 rubble, top 0.0 m, ruin kit"
        else:
            label="run-20 model"
        if events!=([] if stage=="whole" else [(str(n),label)]):
            raise ValueError(("State selection",stage,events))
        if ("Map view: building village_house_4 ruin kit:" in step)!=(n>0 and not models):
            raise ValueError("Unexpected overlay at "+stage)
        if re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",step)!=[k for k in POSES if k.startswith(stage+"_")]:
            raise ValueError("Missing or mistimed camera at "+stage)


def run(mode):
    folder=WORK/mode
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    rig=lambda k:day[k]+" "+day["Village"][k]
    if (read(folder/"files.json")!={p:digest(TRIAL/p) for p in (*CORE[1:],HIP,GABLE)}
        or signature(WORK,mode,"script")!=digest(HERE/"fall.ps1") or re.search(BAD,logs)
        or "Battle view done:" not in logs or "LogExit: Exiting." not in logs
        or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs
        or "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey), 197 fence panels" not in logs
        or re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=
             ["overcast",rig("cloud")]+[rig("sun"),rig("cloud")]*5
        or logs.count("taken with size: 1920 x 1080")!=len(POSES)):
        raise ValueError("Inspect "+mode+" Battle run")
    switched(logs,mode=="Models")


def camera(view,a,b):
    match(view,a,b,targets={})
    for c in (a,b):
        pose=(*c["eye_sim_m"],c["eye_z_m"])
        if view in ("street","corner"):
            pose+=c["pitch_deg"],c["yaw_deg"],c["fov_h_deg"]
        np.testing.assert_allclose(pose,EYES[view.removesuffix("Sun")],atol=.003,rtol=0)


def pictures():
    return {k:tuple(frame(k,c,WORK,"Models",POSES) for c in (False,True)) for k in POSES}


def changed(a,b):
    def pixels(p):
        with Image.open(p) as im:
            return np.asarray(im,dtype=np.int16)[:,:,:3]
    return int(np.count_nonzero(np.max(abs(pixels(a)-pixels(b)),axis=2)>22))


def measures(photos):
    for key,(a,b) in photos.items():
        stage,view=key.split("_")
        earlier={"back":"open","reset":"whole"}.get(stage)
        delta=changed(a,b)
        replay=[changed(cur,ref) for cur,ref in zip((a,b),photos[earlier+"_"+view])] if earlier else []
        yield key,delta,replay


def evidence(key,delta,replay):
    stage,view=key.split("_")
    if stage in ("whole","reset"):
        if delta>2500:
            raise ValueError("Controls do not agree "+key)
    elif delta<{"game150":400,"game90":900,"game40":4800,"game40Sun":4800,
                "street":25000,"corner":25000}[view]:
        raise ValueError("No clear model change "+key)
    if stage in ("back","reset"):
        # Close views also contain moving foliage and sky. Keep a much
        # stricter bound for the downward-looking game camera.
        if len(replay)!=2 or max(replay)>(500 if view.startswith("game") else 50000):
            raise ValueError("Inspect the return to "+key)


def check(valid):
    verify(full=True)
    family()
    for mode in ("Control","Models"):
        run(mode)
    photos=pictures()
    for k,pair in photos.items():
        meta=[p.parent/(k+".json") for p in pair]
        camera(k.split("_")[1],*map(read,meta))
        for path,sidecar,stamp in zip(pair,meta,("packages.json","base.json"),strict=True):
            if not (path.stat().st_mtime_ns>=sidecar.stat().st_mtime_ns>=(WORK/stamp).stat().st_mtime_ns):
                raise ValueError("Check capture order "+k)
            valid(path,(1920,1080))
    for key,delta,replay in measures(photos):
        evidence(key,delta,replay)
        print(key,delta,"revisit",replay)
    return photos


def cards(valid,image):
    pairs=check(valid)
    steps={"Intact":"whole","Light":"light","Structural":"open","Partial collapse":"partial","Ruin":"ruin"}
    def card(name,note,cameras,reset=False):
        keys={label+stage:k+"_"+v for label,v in cameras.items() for stage,k in steps.items()}
        start=next(iter(cameras))+"Structural"
        keys={start:keys[start],**keys}
        if reset:
            keys.update({"Back to structural":"back_game40","Reset":"reset_game40"})
        def side(at):
            return {label:image(pairs[k][at]) for label,k in keys.items()}
        return dict(name=name,note=note,source="Unreal · private Battle map · staged damage",
                    primary="Modelled",baseline="Fallback",views=side(0),installed=side(1))
    return [
        card("House collapse",
             "Compare the same house at 40 m. The upstairs corner opens first. The rear wing stays up until the final collapse. These are five manually selected states. Reset returns control to the game.",
             {"":"game40"},True),
        card("Damage up close",
             "Try Corner · Light to see the plaster give way to mortar and brick. Partial collapse reveals the painted landing, doorway and radiators. The garden and service wire stay in place.",
             {"Corner · ":"corner","Street · ":"street"}),
        card("Damage at distance",
             "Look for the pink house next to the parked car. At 150 m the shape of the surviving roof carries most of the difference.",
             {"150 m · ":"game150","90 m · ":"game90"}),
        card("Damage in sun",
             "The same five states at 40 m in low sun. Check the remaining roof, floorboards and rubble in shadow.",
             {"":"game40Sun"})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
