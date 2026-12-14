"""Identify visible EDP kit slots from an isolated material pass in Battle."""
import re,json
from pathlib import Path
import numpy as np
from bracken_check import VIEWS,PLAN,COVER,c,series,read,digest,camera,HERE
from step_contact import ROOT,TRIAL,independent,support,fresh
import satchel_project as canvas
import twill_project as tw

KEYS=("edp40","path","edp90")
MARK=tw.WORK/"Trace"
D=ROOT/"Trace/Cloud"
SRC=ROOT/"edp.json"
REPORT=ROOT/"roles.json"


def identify(original,marked,minimum):
    if not original.size or original.shape!=marked.shape or original.ndim!=3 or original.shape[2]!=3:
        raise ValueError("Unmatched RGB")
    def dominance(pic):
        x=pic.astype(np.int16)
        return x-np.maximum(np.roll(x,1,axis=2),np.roll(x,-1,axis=2))
    gap=dominance(marked)
    # The shaded jacket reads around 56 in the marked channel. Use colour
    # separation for identification and reserve the floor for near-black areas.
    mask=(marked>55)&(gap>40)&(gap-dominance(original)>38)
    counts=mask.sum(axis=(0,1)).tolist()
    high,second=sorted(counts,reverse=True)[:2]
    role=counts.index(high)+1 if high>=minimum and high>8*second else None
    return dict(role=role,counts=counts)


def regions(key):
    if key=="path":
        return {"pack":(np.s_[260:394,808:899],300),
                "jacket":(np.s_[243:416,906:1006],300),
                "legs":(np.s_[462:619,826:1062],300)}
    x,y=c.FOCUS[key]
    r=36 if key=="edp40" else 18
    return {"body":(np.s_[y-r:y+r,x-r:x+r],24)}


def roster():
    tw.verify("Trace")
    for name,path in dict(script=HERE/"step_trace.ps1",plan=PLAN,sky=HERE/"daylight.json",
            inputs=MARK/"bindings.json",runtime=MARK/"Trial/Binaries/Win64/UnrealEditor-Contention.dll").items():
        if c.signature(D.parent,"Cloud",name)!=digest(path):raise ValueError("Capture changed "+name)
    dll="Binaries/Win64/UnrealEditor-Contention.dll"
    if digest(TRIAL/dll)!=digest(MARK/"Trial"/dll):raise ValueError("Different Battle code")
    log=(D/"Cloud.log").read_text(encoding="utf-8-sig")
    c.playback(log,"Cloud")
    if re.findall(r"Map view: ground cover ([^\r\n]+)",log)!=[COVER,COVER]:
        raise ValueError("Ground cover count changed")
    shots=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if (list(map(int,shots))!=[round(VIEWS[k][0]*30)-1 for k in KEYS]
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(KEYS)
        or log.count("taken with size: 1920 x 1080")!=len(KEYS)):
        raise ValueError("Wrong shot order")
    refs=series("Edge","Cloud")
    result={}
    for i,k in enumerate(KEYS,1):
        img=D/f"Cloud_{i:02}_{k}.png"
        meta=D/(k+".json")
        if not (D/"plan.sha256").stat().st_mtime_ns<meta.stat().st_mtime_ns<=img.stat().st_mtime_ns:
            raise ValueError(k)
        c.valid(img,(1920,1080))
        camera(k,read(meta),"Cloud",refs[k][1])
        a=c.photo(refs[k])
        b=c.photo((img,))
        measures={part:identify(a[box],b[box],limit) for part,(box,limit) in regions(k).items()}
        print(k,measures,flush=True)
        result[k]=dict(samples=measures,reference=digest(refs[k][0]),marked=digest(img),camera=digest(meta))
    return result


def sources():
    report=read(SRC)
    if report["script"]!=digest(HERE/"step_source.py"):raise ValueError("Source script changed")
    canvas.survey()
    for role in (1,2,3):
        tag=f"edp_{role}"
        doc=report["entries"][tag]
        anim=fresh(tag)
        if doc["poses"]!=digest(ROOT/(tag+"_poses.json")) or len(doc["levels"])!=3:
            raise ValueError("Check poses and LODs")
        reference=read([None,canvas.base.ROOT.parent/"survey.json",canvas.SURVEY][role]) if role<3 else None
        for i,row in enumerate(doc["levels"]):
            file=Path(row["file"])
            suffix=f"_lod{i}" if i else ""
            if (file.name!=f"soldier_{tag}{suffix}.fbx" or digest(file)!=row["sha"]
                or (reference and row["sha"]!=reference[i]["digest"]) or row["maxHeadErrorCm"]>.001):
                raise ValueError("Check EDP geometry")
            for motion in ("Walk","Run","Kneel"):
                result=support(*(row["feet"][side]["clips"][motion] for side in ("l","r")))
                if result!=row["result"][motion] or result["frames"]!=len(anim["clips"][motion]["frames"]):
                    raise ValueError("Pose data changed")


def close(samples):
    if set(samples)!={"pack","jacket","legs"}:raise ValueError("Check all areas")
    matches={row["role"] for row in samples.values()}
    if len(matches)!=1 or None in matches:raise ValueError("No consistent close match")
    return matches.pop()


def main():
    sources()
    frames=roster()
    role=close(frames["path"]["samples"])
    report=dict(script=digest(Path(__file__)),source=digest(SRC),frames=frames,close=role,
                log=digest(D/"Cloud.log"),materials=digest(MARK/"bindings.json"))
    independent(REPORT,ROOT).write_text(json.dumps(report,indent=1))


if __name__=="__main__":main()
