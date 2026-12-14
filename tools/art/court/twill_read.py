"""Measure local colour separation in matched, original Battle pixels."""
import numpy as np
from twill_check import photo, review
from gallery import valid

# Each field sample lies one to two radii to either side of the changed region.
AREAS={40:(1520,935,40),90:(1107,639,18)}


def values(a):
    luma=a@[.2126,.7152,.0722]
    red=a[:,0]-a[:,1]
    return np.array([np.median(luma),np.median(red)])


def local(groups,sky,height):
    x,y,r=AREAS[height]
    def crop(mode,prefix,tag):
        shot=groups[mode][prefix+sky][f"edp{height}"+tag]
        return photo(shot)[y-r:y+r,x-2*r:x+2*r].astype(np.int16)
    frames={}
    mask=np.ones((2*r,4*r),bool)
    for prefix,tag in (("Plain","Plain"),("","Tint")):
        old,new=(crop(m,prefix,tag) for m in ("Reference","Dyed"))
        mask &= np.abs(old-new).max(axis=-1)>22
        frames[tag]=new
    if mask.sum()<30 or mask[:,:r].any() or mask[:,-r:].any():
        raise ValueError("Recheck subject and grass samples")
    results={}
    for tag,frame in frames.items():
        subject=values(frame[mask])
        grass=values(np.concatenate((frame[:,:r],frame[:,-r:]),axis=1).reshape(-1,3))
        results[tag]=np.round(subject-grass,1).tolist()
    return int(mask.sum()),results


if __name__=="__main__":
    groups=review(valid)
    print("Sky, height, pixel count, subject minus grass (luma, red-green)")
    for sky in ("Cloud","Sun"):
        for h in AREAS:print(sky,h,*local(groups,sky,h))
