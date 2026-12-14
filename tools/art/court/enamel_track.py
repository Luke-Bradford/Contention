"""Estimate how closely the paint patch tracks the moving cab across the side view."""
import json
from PIL import Image
import numpy as np
from drive_track import door
from enamel_check import SCRIPT,WORK,movie,read,digest


def rear_window(frame):
    # Horizontal registration from the blue square and the dark vertical gap between doors.
    # Sample a rectangle of paint on the rear door below its window, clear of the handle.
    x,y=np.rint(door(frame)).astype(int)
    strip=frame[y-30:y+29,x-89:x-51,:3].mean((0,2))
    scale=88-int(np.argmin(np.convolve(strip,[1.,1.,1.],"valid")))
    if not 57<=scale<=83:raise ValueError("Check door registration")
    col=x-np.rint(np.linspace(1.36,2.69,76)*scale).astype(int)
    plane=frame[y-25:y+4,:,:3].astype(np.float32).mean(2)
    return (int(x),scale),plane[:,col]


def compare(samples,ref):
    z=samples-samples.mean((1,2),keepdims=True)
    norm=np.linalg.norm(z,axis=(1,2))
    if min(norm)<2:raise ValueError("Blank door")
    z=z/norm[:,None,None]
    matched=(z*z[ref]).sum((1,2))
    moved=(z*np.roll(z[ref],24,axis=1)).sum((1,2))
    return matched,moved


def main():
    view="Side"
    record=read(WORK/"motion.json")
    if record["takes"][view]["source"]!=movie.check(view,WORK,SCRIPT):raise ValueError("Check side take")
    paths=movie.files(view,WORK)[2]
    data=[]
    for p in paths:
        with Image.open(p) as pic:data.append(rear_window(np.asarray(pic)))
    points,signal=zip(*data)
    scores,shift=compare(np.stack(signal),85)
    print("Marker X range",np.ptp(np.array(points)[:,0]),"Door baseline in pixels",sorted(set(np.array(points)[:,1].tolist())))
    print("Correlation, aligned and 24 samples out of register")
    for a in (scores,shift):print(np.percentile(a,[0,5,50,95,100]))
    report=dict(footage=digest(WORK/"motion.json"),reference=85,markers=points,
                score=scores.tolist(),shifted=shift.tolist())
    (WORK/"tracking.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":main()
