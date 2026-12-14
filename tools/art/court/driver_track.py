"""Compare the moving cab window with the matched, empty paint run."""
import json
import numpy as np
from drive_track import door,statistics,point
from drive_check import pairs
from driver_check import WORK,SCRIPT,movie,read,rgb,digest
from enamel_check import WORK as EMPTY,SCRIPT as PREVIOUS


def window(a,b):
    x,y=door(a)
    dx,dy=door(b)
    if max(abs(dx-x),abs(dy-y))>2:raise ValueError("Cab moved between runs")
    x,y=int(round(x)),int(round(y))
    diff=np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)>15
    # Side glass and paint immediately below. Skip the blue door marker.
    glass=int(diff[y-96:y-49,x-50:x+87].sum())
    paint=int(diff[y-40:y-17,x-50:x+87].sum())
    return x,y,glass,paint


def wheel_differences(a,b,x):
    # Two 120 px windows around the wheel centres, fixed to the door.
    if a.shape!=b.shape or a.shape[:2]!=(1080,1920):raise ValueError("Check side view")
    counts=[]
    for h in (x-148,x+227):
        if h<60 or h>1860:raise ValueError("Wheel outside view")
        region=np.s_[576:696,h-60:h+60]
        diff=np.abs(a[region].astype(np.int16)-b[region].astype(np.int16)).max(axis=2)
        counts.append(int((diff>15).sum()))
    return counts


def tracking():
    view="Side"
    for work,script in [(WORK,SCRIPT),(EMPTY,PREVIOUS)]:
        record=read(work/"motion.json")
        if movie.check(view,work,script)!=record["takes"][view]["source"]:raise ValueError("Check footage")
    old,_,before=movie.files(view,EMPTY)
    new,_,after=movie.files(view,WORK)
    pairs(read(old/"camera.json"),read(new/"camera.json"))
    result=[]
    wheels=[]
    for a,b in zip(before,after,strict=True):
        left,right=rgb(a),rgb(b)
        row=window(left,right)
        result.append(row)
        wheels.append(wheel_differences(left,right,row[0]))
    print("Max changed pixels per wheel area",np.max(wheels,axis=0),flush=True)
    if np.max(wheels)>144:raise ValueError("Check changes on the wheels")
    data=np.array(result)
    for i,tag in [(0,"marker"),(2,"glass"),(3,"paint")]:
        print(tag,np.percentile(data[:,i],[0,5,50,95,100]),flush=True)
    if np.ptp(data[:,0])<900 or min(data[:,2])<100 or min(data[:,2]-data[:,3])<60:
        raise ValueError("Check driver visibility during travel")
    rotation=statistics(np.array([point(p) for p in after]),movie.FPS)
    print(rotation,flush=True)
    info=dict(empty=digest(EMPTY/"motion.json"),occupied=digest(WORK/"motion.json"),
              frames=result,rimDifferences=wheels,wheels=rotation)
    (WORK/"tracking.json").write_text(json.dumps(info,indent=1))


if __name__=="__main__":tracking()
