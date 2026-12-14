"""Read paired game frames, measure the optional team tint and locate the same figure."""
import argparse,json
import numpy as np
from PIL import Image
from squad_light import (OUT,RECORD,HERE,TRIAL,COUNT,cameras,folder,read,digest,c,clips,independent)

REPORT=OUT/"visibility.json"
SKIES=("Sun","Cloud")
SAMPLES=tuple(range(0,COUNT,5))+(COUNT-1,)


def measure(key,before,after,x,y):
    # A narrow search near the same member of the squad. Clothing shifts toward
    # blue on ADC and toward red on EDP. Do not use body colour as a substitute.
    r=36 if key.endswith("40") else 18
    left,top=x-r,y-r
    a,b=[f[top:y+r,left:x+r].astype(np.int16) for f in (before,after)]
    if a.shape!=(2*r,2*r,3) or a.shape!=b.shape:raise ValueError("Frame edges")
    signed=1 if key.startswith("edp") else -1
    def colour(frame):return (frame[:,:,0]-frame[:,:,2])*signed
    shift=colour(b)-colour(a)
    mask=shift>11
    if mask.sum()<12:raise ValueError(("No marker",key,x,y,int(mask.sum())))
    rows,cols=np.nonzero(mask)
    cx,cy=round(left+float(np.median(cols))),round(top+float(np.median(rows)))
    if max(abs(cx-x),abs(cy-y))>.78*r:raise ValueError(("Check marked figure",key,cx,cy))
    return (cx,cy)


def detail(key,before,after,centre):
    x,y=centre
    # Surrounding reference ring is outside the body, and can include the shadow,
    # road, markings and verge. Treat it as a local contrast sample only.
    r=36 if key.endswith("40") else 18
    region=np.s_[y-r:y+r,x-r:x+r]
    a,b=[f[region].astype(np.int16) for f in (before,after)]
    signed=1 if key.startswith("edp") else -1
    raw=(a[:,:,0]-a[:,:,2])*signed
    lit=(b[:,:,0]-b[:,:,2])*signed
    shift=lit-raw
    mask=shift>11
    if mask.sum()<12:raise ValueError(("Too few pixels",key,x,y))
    def stats(v):return round(float(np.median(v)),2)
    yy,xx=np.ogrid[-r:r,-r:r]
    rim=(np.maximum(np.abs(xx),np.abs(yy))>=.82*r)&(np.abs(shift)<6)
    luma=a@np.array([.2126,.7152,.0722])
    return dict(x=x,y=y,pixels=int(mask.sum()),opposite=int(np.sum(shift < -11)),
                shift=stats(shift[mask]),off=stats(raw[mask]),on=stats(lit[mask]),
                body=stats(luma[mask]),terrain=stats(luma[rim]))


def location(key,centre,a,b):
    for _ in range(2):
        centre=measure(key,a,b,*centre)
    return detail(key,a,b,centre)


def track(key,paths):
    def sample(i,start):
        frames=[]
        for path in paths:
            with Image.open(path[i]) as im:
                if im.size!=(1920,1080):raise ValueError(im.size)
                frames.append(np.asarray(im.convert("RGB")))
        return location(key,start,*frames)
    pivot=SAMPLES.index(60)
    mid=sample(60,c.FOCUS[key])
    values={60:mid}
    for order in (SAMPLES[pivot+1:],SAMPLES[:pivot][::-1]):
        prev=mid
        for i in order:
            now=sample(i,(prev["x"],prev["y"]))
            values[i]=prev=now
    return [dict(frame=i,**values[i]) for i in SAMPLES]


def tracks(key,skies):
    if set(skies)!=set(SKIES):raise ValueError("Missing light")
    a,b=(skies[s] for s in SKIES)
    if any([d["frame"] for d in group]!=list(SAMPLES) for group in (a,b)):
        raise ValueError("Gaps in paired samples")
    delta=[max(abs(x["x"]-y["x"]),abs(x["y"]-y["y"])) for x,y in zip(a,b,strict=True)]
    if max(delta)>(12 if key.endswith("40") else 7):raise ValueError(("Drift between skies",key,delta))
    return [[x["frame"],round((x["x"]+y["x"])/2),round((x["y"]+y["y"])/2)] for x,y in zip(a,b,strict=True)]


def analyse(data,preview=False):
    stats={}
    for key in c.FOCUS:
        studies=stats[key]={}
        for sky in SKIES:
            if (sky+"Tint",key) not in data and preview:continue
            paths=[data[case,key] for case in (sky,sky+"Tint")]
            cache=folder(sky+"Tint",cameras()[key])/(key+"_read.json")
            inputs=dict(script=digest(HERE/"squad_read.py"),aim=list(c.FOCUS[key]),
                        files=[[digest(p[i]) for i in SAMPLES] for p in paths])
            prev=read(cache) if cache.exists() else {}
            if prev.get("inputs")!=inputs:
                runs=track(key,paths)
                independent(cache,OUT).write_text(json.dumps(dict(inputs=inputs,samples=runs),indent=1))
            observations=read(cache)["samples"]
            studies[sky]=observations
            print(key,sky,summary(observations),flush=True)
    if not preview:
        focus={k:tracks(k,r) for k,r in stats.items()}
        report=dict(stamp=digest(RECORD),script=digest(HERE/"squad_read.py"),focus=focus,samples=stats)
        independent(REPORT,OUT).write_text(json.dumps(report,indent=1))


def summary(rows):
    def stats(k):
        v=[r[k] for r in rows]
        return [min(v),round(float(np.median(v)),2),max(v)]
    d=[round(abs(r["body"]-r["terrain"]),1) for r in rows]
    return dict(start=[rows[0]["x"],rows[0]["y"]],end=[rows[-1]["x"],rows[-1]["y"]],
        pixels=stats("pixels"),opposite=stats("opposite"),shift=stats("shift"),off=stats("off"),on=stats("on"),
        weakest=[rows[d.index(min(d))]["frame"],min(d)],under10=sum(x<10 for x in d))


def inspect():
    report=read(REPORT)
    if report["stamp"]!=digest(RECORD) or report["script"]!=digest(HERE/"squad_read.py"):
        raise ValueError("Stale reading")
    result={k:tracks(k,report["samples"][k]) for k in c.FOCUS}
    if result!=report["focus"]:raise ValueError("Unexpected focus")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    if args.preview:
        paths={}
        for s in SKIES:
            for k in c.FOCUS:
                for name in (s,s+"Tint"):
                    file=folder(name,cameras()[k])/"takes.json"
                    if file.exists():
                        path=TRIAL/"Saved/Capture"/read(file)[k]
                        paths[name,k]=[path/f"frame_{i:02}.png" for i in range(COUNT)]
    else:
        paths={k:v[0] for k,v in clips(verify_frames=True).items()}
    analyse(paths,args.preview)
