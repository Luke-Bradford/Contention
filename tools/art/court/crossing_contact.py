"""Use the unchanged road as a control for the EDP boot disappearing on contact."""
from crossing_project import ROOT,TRIAL,SOURCE,read,digest,independent
from crossing_check import camera,checked,photo,compare
from crossing_motion import COUNT,shots,timing

FRAMES={"Landing":60,"Planted":64}


def results(groups):
    d=ROOT/"Original/Boots"
    log=checked(d.parent,"Boots","Base","Cloud","crossing_contact.ps1")
    original=read(d/"takes.json")
    timing(log,"Boots",original)
    current=read(ROOT/"Movement/Boots/takes.json")
    rows={}
    for key,tag in original.items():
        for suffix in (".json","_end.json"):
            camera(key,read(d/(key+suffix)),"Cloud",groups["Tar","Cloud"][key][1])
        path=SOURCE/"Saved/Capture"/tag
        frames=[independent(path/f"frame_{n:02}.png",path) for n in range(COUNT)]
        if set(frames)!=set(path.glob("*.png")):raise ValueError("Mixed bursts")
        if not (d/(key+".json")).stat().st_mtime_ns<frames[0].stat().st_mtime_ns<frames[-1].stat().st_mtime_ns<(d/(key+"_end.json")).stat().st_mtime_ns:
            raise ValueError("Stale reference")
        if key!="path":continue
        other=shots(current[key])
        for label,n in FRAMES.items():
            a=photo((frames[n],))
            b=photo((other[n],))
            # Upper figure alignment rules out using another phase of the walk.
            # The unchanged uniform patch sits above the ground in both frames.
            patch=(slice(245,394),slice(847,968))
            delta=compare(a[patch],b[patch])
            if delta["over22"]>90:raise ValueError(("Check EDP pose",label,delta))
            rows[label]=(frames[n],other[n])
    return rows


if __name__=="__main__":
    from crossing_check import review
    for label,(left,right) in results(review()).items():
        print(label,left,right)
        for p in (left,right):
            a=photo((p,))
            area=a[575:622,1033:1126]
            print("Warm area",int(((area[:,:,0]-area[:,:,2])>12).sum()),digest(p))
