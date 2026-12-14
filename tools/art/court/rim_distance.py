"""Check the six visible wheel areas against manual detail choices and a repeat."""
import json,math,re
import numpy as np
from PIL import Image
from fleet_check import PARK,project,camera,same_camera,staged
from rim_project import WORK,HERE,read,digest,verify
from rim_check import VIEWS,SCENARIO

CAMERAS=("game40","game90","game150")
BANDS=("auto","near","middle","far","repeat")
ROOT=WORK/"Distance"


def areas(meta):
    boxes=[]
    for x,y,z,yaw in PARK:
        a=math.radians(yaw)
        c,s=math.cos(a),math.sin(a)
        for front in (169,-153):
            # Face of the hub on the street side, in Unreal centimetres.
            # project() adds 144 cm above the supplied origin.
            i,j,k=project(meta,(x+c*front-s*118,y+s*front+c*118,z+52.3-144,yaw))
            i,j,r=round(i),round(j),round(.305*k)
            if r<3 or min(i-r,j-r,1920-i-r,1080-j-r)<0:raise ValueError("Wheel outside frame")
            boxes.append((i,j,r))
    return boxes


def sample(pixels,boxes):
    return [pixels[j-r:j+r,i-r:i+r,:3].astype(float) for i,j,r in boxes]


def evaluate(frames):
    data=np.array([[np.abs(a-b).mean() for a,b in zip(frames[0],g,strict=True)]
                  for g in frames[1:]])
    if data.shape!=(4,6) or not np.isfinite(data).all():
        raise ValueError("Check wheel probes")
    # A nearest sample is informative only when it beats the runner-up
    # by more than a repeat of the automatic camera and a rounding unit.
    winners=[]
    for row in data.T:
        order=np.argsort(row[:3])
        first,second=order[:2]
        wins=row[second]-row[first]>row[3]+1. and row[first]<row[3]+1.
        winners.append(BANDS[first+1] if wins else "unclear")
    return data,winners


def camera_result(frames):
    scores,winners=evaluate(frames)
    # The six projected areas vary slightly. Preserve both ways of weighting them.
    values=np.asarray([[rgb.mean() for rgb in group] for group in frames])
    pooled=[np.concatenate([rgb.ravel() for rgb in group]).mean() for group in frames]
    return dict(perWheel=scores.round(4).tolist(),closest=winners,
                absoluteError=scores.mean(axis=1).round(4).tolist(),
                meanRGB=values.mean(axis=1).round(4).tolist(),
                pooledRGB=np.round(pooled,4).tolist())


def main():
    mode="Tyre"
    verify(mode)
    d=ROOT/mode
    log=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    if re.search(staged.ISSUES,log) or SCENARIO not in log or "LogExit: Exiting." not in log:
        raise ValueError("Inspect the run")
    day=read(HERE/"daylight.json")
    if (re.findall(r"-ContentionAt [\d.]+ s: r.ForceLOD (-?\d+)",log)!=["-1","0","1","2","-1"]*3 or
        log.count("taken with size: 1920 x 1080")!=15 or read(d/"result.json")["ExitCode"] or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",log)!=
            ["overcast",day["cloud"]+" "+day["Village"]["cloud"]]):
        raise ValueError("Check levels and lighting")
    for key,path in (("script",HERE/"rim_distance.ps1"),("inputs",WORK/mode/"model.json"),("views",HERE/"rim_views.json")):
        if staged.signature(ROOT,mode,key)!=digest(path):raise ValueError(key)
    report=dict(project=digest(WORK/mode/"model.json"),log=digest(d/(mode+".log")),
                sequence=BANDS,images={},views={})
    for index,pose in enumerate(CAMERAS):
        ref=read(WORK/"Shots"/mode/(pose+".json"))
        boxes=areas(ref)
        frames=[]
        for j,band in enumerate(BANDS,1):
            key=pose+"_"+band
            meta=d/(key+".json")
            photo=d/f"{mode}_{index*5+j:02}_{key}.png"
            data=read(meta)
            camera(pose,data,VIEWS)
            if not same_camera(data,ref) or photo.stat().st_mtime_ns<meta.stat().st_mtime_ns:
                raise ValueError("Check camera "+key)
            report["images"][key]=dict(frame=digest(photo),camera=digest(meta))
            with Image.open(photo) as im:
                if im.size!=(1920,1080):raise ValueError("Check resolution")
                frames.append(sample(np.asarray(im),boxes))
        result=camera_result(frames)
        report["views"][pose]=dict(boxes=boxes,**result)
        print(pose,boxes,"mean absolute change",result["absoluteError"],result["closest"])
        print("mean RGB per wheel",result["meanRGB"],"per pixel",result["pooledRGB"])
    (ROOT/"review.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":main()
