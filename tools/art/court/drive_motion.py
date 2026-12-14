"""Prove the moving unit came from a game order, then encode the contiguous rendered frames."""
import json,re,subprocess
import numpy as np
from PIL import Image
from drive_project import WORK,HERE,body,read,digest,independent
from drive_check import STATIC,camera,pairs,capture,LIGHT,inputs

CONFIG=HERE/"drive_motion.json"
PLAN=read(CONFIG)
ROOT=WORK/"Motion"
LABELS={"Side":"Side","Front":"Approach","Game":"40 m"}
COUNT=PLAN["frames"]
FPS=30


def validate_run(log,tag):
    shots=re.findall(r'\[\s*(\d+)\]LogCore: Display: Tracing Screenshot "frame_(\d+)" taken with size: 1920 x 1080',log)
    expected=[(434+i,i) for i in range(COUNT)]
    if [(int(i),int(n)) for i,n in shots]!=expected:
        raise ValueError("Missing or out-of-order frame "+tag)
    commands=re.findall(r"\[\s*(\d+)\]LogContention: Display: -ContentionAt [\d.]+ s: (Contention\.(?:CaptureBurst|Select|Move)[^\r\n]*)",log)
    if commands!=[("419","Contention.Select 9"),("434",f"Contention.CaptureBurst {COUNT} {tag}"),
                  ("449","Contention.Move 264 108"),("454","Contention.Select")]:
        raise ValueError(("Different drive commands",commands))
    if (re.findall(r"Selection: squads (\[.*?\])",log)!=["[9]","[]"]
        or re.findall(r"Orders: move squads [^\r\n]+",log)!=["Orders: move squads [9] to (264.0, 108.0) m at normal pace on tick 301"]):
        raise ValueError("Check accepted movement")


def files(view,work=WORK):
    d=work/"Motion"/view/"Current"
    tag=(d/"take.txt").read_text(encoding="utf-8-sig").strip()
    if view not in LABELS or not re.fullmatch("Drive_"+view+"_[a-f0-9]{32}",tag):
        raise ValueError("Bad take ID")
    folder=work/"Current/Trial/Saved/Capture"/tag
    frames=[independent(folder/f"frame_{i:02}.png",folder) for i in range(COUNT)]
    if set(frames)!=set(folder.glob("*.png")):raise ValueError("Check drive frame set")
    return d,tag,frames


def check(view,work=WORK,script="drive_motion.ps1"):
    d,tag,frames=files(view,work)
    log=capture(work/"Motion"/view,"Current",script,["overcast",LIGHT],work=work)
    if (d/"views.sha256").read_text(encoding="utf-8-sig").strip().lower()!=digest(CONFIG):
        raise ValueError("Different camera plan")
    validate_run(log,tag)
    first=read(d/"camera.json")
    pairs(first,read(d/"repeat.json"))
    if view=="Game":
        camera("game40",first,{"game40":PLAN["poses"][view]},ground=.37053)
    else:
        camera(view,first,PLAN["poses"])
    record=dict(take=tag,log=digest(d/"Current.log"),camera=digest(d/"camera.json"),
                repeat=digest(d/"repeat.json"),frames=[digest(p) for p in frames])
    # The blue patch can move under the same lighting. Check the scene content as well.
    def rgb(i):
        with Image.open(frames[i]) as im:
            if im.size!=(1920,1080) or im.format!="PNG":raise ValueError(frames[i])
            return np.asarray(im.convert("RGB"),dtype=np.int16)
    def difference(a,b):
        return int((np.abs(a-b).max(axis=2)>22).sum())
    start,end=rgb(1),rgb(-1)
    delta=difference(start,end)
    repeat=difference(end,rgb(-6))
    mid=rgb(85)
    if delta<(500 if view=="Game" else 25000) or repeat>delta*.1 or min(difference(start,mid),difference(mid,end))<.1*delta:
        raise ValueError(("Inspect displacement",view,delta,repeat))
    record.update(changed=delta,repeatPixels=repeat,poster=85)
    return record


def encode(view,work=WORK):
    import imageio_ffmpeg as ff
    d,tag,frames=files(view,work)
    tmp=independent(d/"encoding.mp4",d)
    output=independent(d/"drive.mp4",d)
    # One game frame per video frame. Preserve full resolution and original duration.
    command=[ff.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-y",
             "-framerate",str(FPS),"-start_number","0","-i",str(frames[0].parent/"frame_%02d.png"),
             "-an","-c:v","libx264","-pix_fmt","yuv420p","-crf","15","-threads","4",
             "-preset","fast","-g",str(FPS),"-movflags","+faststart",str(tmp)]
    subprocess.run(command,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    it=ff.read_frames(str(tmp),output_params=["-threads","2"])
    try:
        info=next(it)
        if tuple(info["size"])!=(1920,1080) or info["fps"]!=FPS or abs(info["duration"]-COUNT/FPS)>.01:
            raise ValueError(info)
        n=0
        for n,data in enumerate(it,1):
            if n in (1,86,COUNT):
                with Image.open(frames[n-1]) as raw:
                    reference=np.asarray(raw.convert("RGB"),dtype=np.int16)
                diff=np.abs(np.frombuffer(data,dtype=np.uint8).reshape(reference.shape)-reference)
                if diff.mean()>4:raise ValueError(("Encoded frame",view,n,diff.mean()))
        if n!=COUNT:raise ValueError("Wrong duration")
    finally:it.close()
    tmp.replace(output)
    return digest(output)


def clips(record,work=WORK,script="drive_motion.ps1"):
    if (digest(CONFIG)!=record["config"] or digest(work/"Current/model.json")!=record["cab"]
        or digest(HERE/"drive_motion.py")!=record["processor"]):
        raise ValueError("Stale transport footage")
    result=[]
    for view,label in LABELS.items():
        d,_,frames=files(view,work)
        take=record["takes"][view]
        if take["source"]!=check(view,work,script):raise ValueError("Recapture "+view)
        result.append((label,frames[take["source"]["poster"]],d/"drive.mp4",take["movie"]))
    return result


def review():
    inputs("Current",False)
    record=dict(cab=digest(body("Current")),config=digest(CONFIG),processor=digest(HERE/"drive_motion.py"),
                stills=digest(STATIC/"review.json"),takes={})
    for view in LABELS:
        src=check(view)
        print(view,src["changed"],src["repeatPixels"],flush=True)
        record["takes"][view]=dict(source=src,movie=encode(view))
    (WORK/"review.json").write_text(json.dumps(record,indent=1))


if __name__=="__main__":review()
