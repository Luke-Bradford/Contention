"""Match time, action and pose on the two animation comparisons."""
from pathlib import Path
import argparse,json
import numpy as np
from squad_light import TRIAL,HERE,c,conditions,contract,video,folder,digest,read,independent,COUNT
import step_project as current
import step_fitted as fitted
from bracken_check import camera,series
from step_contact import check_sources

ROOT=current.ROOT
RECORD=ROOT/"comparison.json"
STEPS={"path":(56,60,62,63,64,65,68),"heel":(52,56,60,64,68)}
AREA={"path":np.s_[517:672,936:1160],"heel":np.s_[592:839,666:1025]}


def collect(project,ref):
    original=project is None
    variant="step_motion.ps1" if project is current else "step_fitted.ps1"
    d=folder("Cloud","Boots") if original else project.ROOT/"Light/Cloud/Boots"
    trial=TRIAL if original else project.TRIAL
    expected=contract("Cloud")
    if not original:
        expected.update(script=HERE/variant,inputs=project.RECORD,
                        runtime=trial/"Binaries/Win64/UnrealEditor-Contention.dll")
    for name,p in expected.items():
        if digest(p)!=c.signature(d.parent,"Boots",name):raise ValueError(("Capture changed",p))
    log=(d/"Boots.log").read_text(encoding="utf-8-sig")
    conditions(log,"Cloud")
    tags=read(d/"takes.json")
    video.timing(log,"Boots",tags)
    files={}
    report=dict(log=digest(d/"Boots.log"),takes=tags)
    for key,tag in tags.items():
        place=trial/"Saved/Capture"/tag
        files[key]=frames=[independent(place/f"frame_{i:02}.png",place) for i in range(COUNT)]
        if set(frames)!=set(place.glob("*.png")):raise ValueError("Mixed footage")
        ends=[d/(key+s+".json") for s in ("","_end")]
        for p in ends:camera(key,read(p),"Cloud",ref[key][1])
        if not ends[0].stat().st_mtime_ns<frames[0].stat().st_mtime_ns<frames[-1].stat().st_mtime_ns<ends[1].stat().st_mtime_ns:
            raise ValueError("Old frame "+key)
        report[key]=[digest(p) for p in ends+frames]
    return files,report


def changed(x,y):
    delta=np.abs(x.astype(np.int16)-y.astype(np.int16))
    return int((delta.max(2)>22).sum())


def evidence(both):
    control=read(ROOT/"steps.json")
    if control["script"]!=digest(HERE/"step_contact.py") or control["sources"]!=check_sources():
        raise ValueError("Check sole analysis")
    ref=series("Edge","Cloud")
    groups={"Old":None,"Current":current}
    if both:groups["Fitted"]=fitted
    films={}
    logs={}
    for name,project in groups.items():
        films[name],logs[name]=collect(project,ref)
    report=dict(sets=logs,inputs=digest(ROOT/"steps.json"),script=digest(Path(__file__)),delta={})
    for key,ids in STEPS.items():
        samples=report["delta"][key]={}
        for i in ids:
            past=c.photo((films["Old"][key][i],))
            active=c.photo((films["Current"][key][i],))
            region=AREA[key]
            figures=dict(animation=changed(past,active),ankle=changed(past[region],active[region]))
            if both:
                shoe=c.photo((films["Fitted"][key][i],))
                figures.update(body=changed(shoe,active),boot=changed(shoe[region],active[region]))
            samples[str(i)]=figures
    return films,report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--first",action="store_true")
    both=not p.parse_args().first
    _,report=evidence(both)
    for key,stats in report["delta"].items():print(key,stats,flush=True)
    if both:independent(RECORD,ROOT).write_text(json.dumps(report,indent=1))
