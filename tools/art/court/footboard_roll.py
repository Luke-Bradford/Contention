"""Check the periodic wheel signal against a second capture at twice the sample rate."""
import json,re
import numpy as np
from drive_track import statistics,point
from drive_motion import COUNT,PLAN,CONFIG,files,check
from footboard_check import WORK,SCRIPT,digest,signature,capture,read,LIGHT,camera,pairs
from footboard_project import independent
from footboard_track import watch,check as stencil
from PIL import Image


def rotation():
    root=WORK/"Rotation"
    d=root/"Current"
    tag=(d/"take.txt").read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch("Roll_Side_[a-f0-9]{32}",tag):raise ValueError(tag)
    if signature(root,"Current","views")!=digest(CONFIG):raise ValueError("Camera plan")
    log=capture(root,"Current","footboard_roll.ps1",["overcast",LIGHT],fps=60,work=WORK)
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
    pairs(meta,read(files("Side",WORK)[0]/"camera.json"))
    folder=WORK/"Current/Trial/Saved/Capture"/tag
    paths=[independent(folder/f"frame_{i:02}.png",folder) for i in range(COUNT*2)]
    if set(paths)!=set(folder.glob("*.png")):raise ValueError("Check rotation take")
    return paths


def main():
    current=read(WORK/"motion.json")
    if current["takes"]["Side"]["source"]!=check("Side",WORK,SCRIPT):raise ValueError("Check drive")
    frames=rotation()
    data=np.asarray([point(p) for p in frames])
    result={"full":statistics(data,60),"even":statistics(data[::2],30),
            "odd":statistics(data[1::2],30),"published":read(WORK/"tracking.json")["rims"]}
    travel=[v["doorPixels"] for v in result.values()]
    if np.ptp(travel)>4:raise ValueError("Different displacement")
    print(result,flush=True)
    points=[]
    signals=[]
    for f in frames:
        with Image.open(f) as shot:
            p,s=watch(np.asarray(shot))
        points.append(p)
        signals.append(s)
    marks=stencil(points,signals)
    print("Door at double rate",marks,flush=True)
    proof=dict(motion=digest(WORK/"motion.json"),frames=[digest(p) for p in frames],marks=marks,
               samples=data.tolist(),result=result)
    (WORK/"Rotation/review.json").write_text(json.dumps(proof,indent=1))


if __name__=="__main__":main()
