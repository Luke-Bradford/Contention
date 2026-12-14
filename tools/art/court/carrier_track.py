"""Track the revised transport against the previous cab and within a rear take."""
import json
from PIL import Image
import numpy as np
from carrier_motion import WORK,HERE,base,movie,REPORT,clips,read,digest
from footboard_track import watch,check

TRACK=WORK/"tracking.json"


def rear(image):
    # The ground marker crosses the left of this crop. Find a dense blue rectangle.
    r,g,b=image[450:502,500:1600,:3].astype(np.int16).transpose(2,0,1)
    columns=np.flatnonzero(((b-r>16)&(g-r>7)&(b-g>5)&(r<90)).sum(0)>=2)
    band=max(np.split(columns,np.where(np.diff(columns)>4)[0]+1),key=len)
    if not 30<=len(band)<=68:raise ValueError("Check rear plate")
    x=500+(int(band[0])+int(band[-1]))/2
    start=int(x)+5
    r,g,b=image[371:450,start:start+95,:3].astype(np.int16).transpose(2,0,1)
    y,u=np.where((r-b>33)&(r-g>34)&(g-b<14))
    if len(u)<78:raise ValueError("Check rear lamp")
    return [x,int(band[-1]-band[0]+1),float(start+np.median(u)),float(371+np.median(y))]


def sweep(samples):
    x,w,lamp,y=np.asarray(samples).T
    spacing=(lamp-x)/w
    if (len(x)!=movie.COUNT or np.ptp(x)<900 or np.max(abs(np.diff(x)))>24 or np.ptp(x[-8:])>2
        or np.ptp(y)<32 or np.max(abs(np.diff(y)))>4 or spacing.min()<.74 or spacing.max()>1.22):
        raise ValueError("Inspect plate and red lens")
    return dict(travel=float(np.ptp(x)),minGap=round(float(spacing.min()),3),maxGap=round(float(spacing.max()),3))


def row(path,fn):
    with Image.open(path) as source:return fn(np.asarray(source))


def side(samples):
    # The new kit is initially hidden. Measure its exposed upper half once the cab turns.
    q=np.array(samples)
    if (q.shape!=(movie.COUNT,3) or np.max(np.abs(q[:,0]))>2 or q[:40,1].max()>400
        or q[85:,1].min()<3100 or q[-8:,1].min()<8600
        or np.any((q[85:,2]<290)|(q[85:,2]>397)) or np.max(np.abs(np.diff(q[85:,2])))>15):
        raise ValueError("Check side silhouette or cab timing")
    return dict(maxShift=float(abs(q[:,0]).max()),endPixels=int(q[-1,1]),distanceBehind=np.round(
        np.percentile(q[85:,2],[0,50,100]),1).tolist())


def passage():
    prior=read(base.WORK/"tracking.json")
    if prior["motion"]!=digest(base.WORK/"motion.json"):raise ValueError("Recheck earlier drive")
    before=movie.files("Side",base.WORK)[2]
    after=movie.files("Side",WORK)[2]
    original=read(base.WORK/"motion.json")["takes"]["Side"]["source"]["frames"]
    if [digest(p) for p in before]!=original:raise ValueError("Changed side control")
    doors=[]
    signals=[]
    samples=[]
    for a,b,old in zip(before,after,prior["frames"],strict=True):
        with Image.open(b) as im:
            now=np.asarray(im)
            info,signal=watch(now)
            doors.append(info)
            signals.append(signal)
            x=info["x"]
            start=max(0,int(x)-470)
            bounds=(start,441,int(x)-211,586)
            with Image.open(a) as source:
                diff=np.asarray(im.crop(bounds),dtype=np.int16)-np.asarray(source.crop(bounds),dtype=np.int16)
            _,u=np.where(abs(diff[:,:,:3]).max(2)>22)
            samples.append([x-old["x"],len(u),float(x-start-np.median(u)) if len(u) else 0.])
    stats=side(samples)
    print("Side",stats,flush=True)
    return dict(door=check(doors,signals),rear=stats,frames=samples)


def run():
    frames=[row(p,rear) for p in movie.files("Rear",WORK)[2]]
    print("Rear",sweep(frames),flush=True)
    return dict(rear=frames,metrics=sweep(frames),side=passage())


def pins():
    return dict(script=digest(HERE/"carrier_track.py"),prior=digest(base.WORK/"tracking.json"),motion=digest(REPORT))


def reviewed():
    if read(TRACK)["inputs"]!=pins():raise ValueError("Recheck rear tracking")
    return clips()


def main():
    clips()
    record=run()
    record["inputs"]=pins()
    TRACK.write_text(json.dumps(record,indent=1))


if __name__=="__main__":main()
