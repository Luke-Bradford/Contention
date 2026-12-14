"""Estimate wheel motion independently of the renderer from the side camera."""
import json, math, re
from PIL import Image
import numpy as np
from drive_motion import files,WORK,digest,PLAN,CONFIG,COUNT,check
from drive_check import capture,read,camera,pairs,LIGHT,signature
from drive_project import independent

ANGLE=np.arange(96)*(math.tau/96)
SIN=np.sin(ANGLE)
COS=np.cos(ANGLE)
OCT=-np.exp(8j*ANGLE)


def door(rgb):
    # Follow the blue door square. The blue deployment line runs lower in the frame.
    red,g,b=rgb[505:546,245:1600,:3].astype(np.int16).transpose(2,0,1)
    y,x=np.where((b-red>45)&(g-red>22)&(b-g>13)&(red<134))
    density=np.bincount(x,minlength=1355)
    best=int(np.argmax(np.convolve(density,np.ones(25),'same')))
    keep=np.abs(x-best)<17
    if keep.sum()<450:raise ValueError("Check door marker")
    return np.array([245.+x[keep].mean(),505.+y[keep].mean()])


def wave(plane,x,y,rx,ry):
    # Contrast at the frequency of the eight pierced holes. Phase is
    # ambiguous by a multiple of 45 degrees in every single frame.
    xx=np.rint(x[:,None]+rx[:,None]*COS).astype(int)
    yy=np.rint(y[:,None]+ry[:,None]*SIN).astype(int)
    return (plane[yy,xx]*OCT).mean(axis=1)


def rim(plane,x,y):
    # Search near the door, then refine centre and horizontal foreshortening.
    du,dv,a=np.mgrid[-26:27:2,-13:14:2,24:33:2].reshape(3,-1)
    u,v=x+du,y+dv
    coarse=wave(plane,u,v,a,a)
    k=np.argmax(abs(coarse))
    du,dv,ra,rb=np.mgrid[-2:3,-2:3,-5:6,-3:4].reshape(4,-1)
    h,w=u[k]+du,v[k]+dv
    r,s=a[k]+ra,a[k]+rb
    signal=sum(wave(plane,h,w,r+delta,s+delta) for delta in (-1,0,1))/3
    k=np.argmax(abs(signal))
    return (h[k],w[k],r[k],s[k],np.angle(signal[k])/8,abs(signal[k]))


def point(frame):
    with Image.open(frame) as pic:
        rgb=np.asarray(pic)
        x,y=door(rgb)
        plane=rgb[548:740,:,:3].mean(axis=2)
    axle=[rim(plane,x+shift,636.-548) for shift in (-148,227)]
    return [x,y,*[float(v) for row in axle for v in row]]


def angles(measured,floor=0.):
    # Each axle has a different resting phase. Combine both observations
    # on the circle before unwrapping, weighted by squared contrast.
    phase=measured[:,[6,12]]
    contrast=measured[:,[7,13]]
    weight=np.maximum(contrast-floor,0.)**2
    signal=(weight*np.exp(8j*(phase-phase[0]))).sum(axis=1)
    if not np.isfinite(signal).all() or min(np.abs(signal))<1.e-6:
        raise ValueError("Missing wheel signal")
    return np.unwrap(np.angle(signal))/8


def statistics(data,fps):
    d=data[:,0]
    hold=fps//3
    step=round(fps*4/30)
    rotation=angles(data)
    # Compare increments, not two cumulative paths which could appear
    # correlated just because they both increase.
    delta=d[step:]-d[:-step]
    turn=rotation[step:]-rotation[:-step]
    if np.ptp(delta)<1 or np.ptp(turn)<.001:raise ValueError("Insufficient motion")
    r=np.corrcoef(delta,turn)[0,1]
    return dict(frames=len(data),doorPixels=round(d[-1]-d[0],2),
                degrees=round(math.degrees(rotation[-1]),2),correlation=round(r,4),
                largestStep=round(math.degrees(np.abs(np.diff(rotation)).max()),2),
                resting=[round(math.degrees(np.ptp(t)),2) for t in (rotation[:hold],rotation[-hold:])],
                sensitivity=[round(math.degrees(angles(data,k)[-1]),2) for k in (1,2,3)])


def rotation():
    root=WORK/"Rotation"
    d=root/"Current"
    tag=(d/"take.txt").read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch("Roll_Side_[a-f0-9]{32}",tag):raise ValueError(tag)
    if signature(root,"Current","views")!=digest(CONFIG):raise ValueError("Camera plan")
    log=capture(root,"Current","drive_roll.ps1",["overcast",LIGHT],fps=60)
    shots=re.findall(r'\[\s*(\d+)\]LogCore: Display: Tracing Screenshot "frame_(\d+)" taken with size: 1920 x 1080',log)
    if (len(shots)!=COUNT*2 or int(shots[0][0]) not in (869,870)
        or [(int(i),int(n)) for i,n in shots]!=[((int(shots[0][0])+n)%1000,n) for n in range(COUNT*2)]
        or f"Contention.CaptureBurst {COUNT*2} {tag}" not in log
        or re.findall(r"Selection: squads (\[.*?\])",log)!=["[9]","[]"]
        or re.findall(r"Orders: move squads [^\r\n]+",log)!=["Orders: move squads [9] to (264.0, 108.0) m at normal pace on tick 301"]):
        raise ValueError("Check the second take")
    meta=read(d/"camera.json")
    camera("Side",meta,PLAN["poses"])
    pairs(meta,read(d/"repeat.json"))
    pairs(meta,read(files("Side")[0]/"camera.json"))
    folder=WORK/"Current/Trial/Saved/Capture"/tag
    paths=[independent(folder/f"frame_{i:02}.png",folder) for i in range(COUNT*2)]
    if set(paths)!=set(folder.glob("*.png")):raise ValueError("Check rotation take")
    return paths


def review():
    check("Side")
    findings={}
    for fps,paths in ((30,files("Side")[2]),(60,rotation())):
        data=np.array([point(p) for p in paths])
        report=statistics(data,fps)
        print(fps,report,flush=True)
        findings[fps]=dict(result=report,frames=[digest(p) for p in paths],samples=data.tolist())
    (WORK/"Rotation/review.json").write_text(json.dumps(findings,indent=1))


if __name__=="__main__":review()
