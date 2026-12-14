"""Check the door print, both reflectors and the visible turning rims across the side take."""
import json,sys
from PIL import Image
import numpy as np
from drive_track import door,point,statistics
from enamel_track import compare
from footboard_check import WORK,HERE,SCRIPT,digest,movie,read


def watch(rgb):
    x,y=map(round,door(rgb))
    r,g,b=rgb[y-19:y+20,x-20:x+21,:3].astype(np.int16).transpose(2,0,1)
    rows,cols=np.where((b-r>43)&(g-r>20)&(b-g>10))
    if len(cols)<360:raise ValueError("Missing blue sign")
    l,t,h,k=[round(v) for v in (*np.percentile(cols,[2,98]),*np.percentile(rows,[2,98]))]
    if not 19<t-l<37 or not 21<k-h<36:raise ValueError(("Door extent",l,t,h,k))
    u=np.rint(np.linspace(l,t,28)).astype(int)
    v=np.rint(np.linspace(h,k,28)).astype(int)
    signal=(r-b)[v[:,None],u]
    cx=x-20+(l+t)/2
    marks=[]
    for left,right in ((x-114,x-27),(x+104,x+183)):
        a=rgb[582:609,left:right,:3].astype(np.int16)
        score=a[:,:,0]-a[:,:,1]
        mask=(score>24)&(a[:,:,0]-a[:,:,2]>35)
        dy,dx=np.where(mask)
        if len(dx)<4:raise ValueError(("Lost reflector",x,left,len(dx)))
        marks.append([round(float(np.median(dx))+left,2),round(float(np.median(dy))+582,2)])
    return dict(x=cx,y=y,lights=marks),signal


def check(data,signal):
    x=np.array([r["x"] for r in data])
    q=np.array([r["lights"] for r in data])
    shift=q[:,:,0]-x[:,None]
    result={}
    for label,vals in (("left",shift[:,0]),("right",shift[:,1]),("row",q[:,:,1])):
        result[label]=np.round(np.percentile(vals,[0,50,100]),2).tolist()
    if (np.ptp(x)<900 or shift[:,0].min()<-111 or shift[:,0].max()>-37
        or shift[:,1].min()<114 or shift[:,1].max()>177 or np.ptp(q[:,:,1])>8):
        raise ValueError(("Check cab and board",result))
    a,b=compare(np.stack(signal),85)
    result.update(aligned=np.round(np.percentile(a,[0,50,100]),3).tolist(),
                  displaced=np.round(np.percentile(b,[0,50,100]),3).tolist())
    if np.median(a)<.72 or np.median(a-b)<.42:raise ValueError(("Inspect print",result))
    return result


def track():
    d,tag,files=movie.files("Side",WORK)
    samples=[]
    patches=[]
    for i,path in enumerate(files):
        with Image.open(path) as source:
            try:row,s=watch(np.asarray(source))
            except ValueError as err:raise ValueError((i,err)) from err
        samples.append(row)
        patches.append(s)
    report=check(samples,patches)
    print("Side",report,flush=True)
    return dict(frames=samples,stats=report)


def main():
    data=track()
    if sys.argv[1:]==["--side"]:return
    record=WORK/"motion.json"
    movie.clips(read(record),WORK,SCRIPT)
    files=movie.files("Side",WORK)[2]
    data["rims"]=statistics(np.asarray([point(p) for p in files]),movie.FPS)
    print(data["rims"],flush=True)
    data.update(motion=digest(record),script=digest(HERE/"footboard_track.py"))
    (WORK/"tracking.json").write_text(json.dumps(data,indent=1))


if __name__=="__main__":main()
