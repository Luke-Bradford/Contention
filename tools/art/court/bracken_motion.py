"""Keep the moving views on the same two materials as the overlay and road studies."""
import json
import numpy as np
import crossing_motion as video
from bracken_blade import ROOT,HERE,TRIAL,independent,digest,read
from bracken_check import validate,camera,review,c,REVIEW

MOTION=ROOT/"motion.json"


def take(study,stills):
    d=ROOT/"Movement"/study
    log=validate(d,"Edge",study,"Cloud","bracken_motion.ps1")
    tags=read(d/"takes.json")
    video.timing(log,study,tags)
    for key,tag in tags.items():
        path=TRIAL/"Saved/Capture"/tag
        frames=[independent(path/f"frame_{n:02}.png",path) for n in range(video.COUNT)]
        if set(frames)!=set(path.glob("*.png")):raise ValueError("Mixed takes")
        ends=[d/(key+s+".json") for s in ("","_end")]
        for shot in ends:camera(key,read(shot),"Cloud",stills[key][1])
        if not ends[0].stat().st_mtime_ns<frames[0].stat().st_mtime_ns<frames[-1].stat().st_mtime_ns<ends[1].stat().st_mtime_ns:
            raise ValueError("Stale capture")
        ref=c.photo(stills[key])
        def change(a,b):
            if a.shape!=(1080,1920,3) or a.shape!=b.shape:raise ValueError("Frame size")
            return int(np.sum(np.abs(a-b).max(2)>22))
        a,b,v,e,f=(c.photo((frames[i],)) for i in (0,54,60,66,119))
        movement=min(change(a,v),change(v,f),change(a,f))
        match=[change(ref,x) for x in (b,v,e)]
        if movement<(10000 if study=="Boots" else 250) or match[1]>=min(match[0],match[2]):
            raise ValueError(("Inspect time",key,movement,match))
        source=dict(log=digest(d/(study+".log")),frames=[digest(p) for p in frames],tag=tag,
                    camera=[digest(p) for p in ends],minimumChange=movement,match=match)
        yield key,frames,d/(key+".mp4"),source


def save_movie(stamp,key,frames,clip,src):
    # Partial runs can be encoded while the remaining cameras are still capturing.
    token=clip.with_suffix(".json.receipt")
    if token.is_file() and clip.is_file():
        old=read(token)
        if old["stamp"]==stamp and old["source"]==src and old["video"]==digest(clip):
            return old["video"]
    sha=video.encode(key,frames,clip)
    independent(token,clip.parent).write_text(json.dumps(dict(source=src,video=sha,stamp=stamp)))
    return sha


def current(groups,encode=False,preview=False):
    stamp=dict(review=digest(REVIEW),script=digest(HERE/"bracken_motion.py"),encoder=digest(HERE/"crossing_motion.py"))
    saved={"stamp":stamp,"takes":{}} if encode else read(MOTION)
    if stamp!=saved["stamp"]:raise ValueError("Rerecord the crossing")
    result={}
    for study in c.PAIRS:
        if preview and not (ROOT/"Movement"/study/"plan.sha256").is_file():continue
        for key,frames,clip,src in take(study,groups["Edge","Cloud"]):
            if encode:
                print(key,src["minimumChange"],src["match"],flush=True)
                saved["takes"][key]=dict(source=src,video=save_movie(stamp,key,frames,clip,src))
            row=saved["takes"][key]
            if row["source"]!=src or row["video"]!=digest(clip):raise ValueError("Take mismatch "+key)
            result[key]=(frames,clip,row["video"])
    if encode and not preview:independent(MOTION,ROOT).write_text(json.dumps(saved,indent=1))
    return result


if __name__=="__main__":current(review(),True)
