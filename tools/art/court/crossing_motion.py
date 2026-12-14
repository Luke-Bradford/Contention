"""Match paired bursts to roster, camera, fixed step, poster and game motion."""
import json,re,subprocess
import numpy as np
from PIL import Image
from crossing_project import ROOT,WORK,TRIAL,HERE,independent,read,digest
from crossing_check import VIEWS,PAIRS,checked,camera,review,REVIEW,compare,photo

MOTION=ROOT/"motion.json"
COUNT=120
FPS=30


def timing(log,study,tags):
    keys=PAIRS[study]
    if tuple(tags)!=keys:raise ValueError("Both views required")
    expected=[]
    starts=[]
    for key in keys:
        tag=tags[key]
        if not re.fullmatch("Crossing_"+key+"_[a-f0-9]{32}",tag):raise ValueError("Take ID")
        start=round((VIEWS[key][0]-2)*FPS)-1
        expected.extend(((start+i)%1000,i) for i in range(COUNT))
        starts.append((start%1000,COUNT,tag))
    commands=re.findall(r"\[\s*(\d+)\]LogContention: Display: -ContentionAt [\d.]+ s: Contention.CaptureBurst (\d+) (\w+)",log)
    if [(int(i),int(n),tag) for i,n,tag in commands]!=starts:raise ValueError(("Burst times",commands,starts))
    shots=re.findall(r'\[\s*(\d+)\]LogCore: Display: Tracing Screenshot "frame_(\d+)" taken with size: 1920 x 1080',log)
    if [(int(i),int(n)) for i,n in shots]!=expected:
        raise ValueError(("Discontinuous frames",len(shots),shots[::COUNT],expected[::COUNT]))


def shots(tag):
    folder=TRIAL/"Saved/Capture"/tag
    frames=[independent(folder/f"frame_{n:02}.png",folder) for n in range(COUNT)]
    if set(frames)!=set(folder.glob("*.png")):raise ValueError("Incomplete or mixed takes")
    return frames


def check(study,stills):
    folder=ROOT/"Movement"
    d=folder/study
    log=checked(folder,study,"Tar","Cloud","crossing_motion.ps1")
    tags=read(d/"takes.json")
    timing(log,study,tags)
    for key,tag in tags.items():
        frames=shots(tag)
        paths=[d/(key+s+".json") for s in ("","_end")]
        for p in paths:
            camera(key,read(p),"Cloud",stills[key][1])
        if not paths[0].stat().st_mtime_ns<frames[0].stat().st_mtime_ns<=frames[-1].stat().st_mtime_ns<paths[-1].stat().st_mtime_ns:
            raise ValueError("Old camera "+key)
        a,b,c=[photo((frames[i],)) for i in (0,60,119)]
        if a.shape!=(1080,1920,3):raise ValueError("Incorrect dimensions")
        delta=[compare(x,y)["over22"] for x,y in ((a,b),(b,c),(a,c))]
        reference=photo(stills[key])
        poster=compare(b,reference)["over22"]
        # Skeletal poses can differ when actors spend more time inside a camera.
        # Check that the middle still matches the crossing time better than adjacent steps.
        neighbours=[compare(photo((frames[i],)),reference)["over22"] for i in (54,66)]
        if min(delta)<(10000 if study=="Boots" else 250) or poster>=min(neighbours):
            raise ValueError(("Inspect motion",key,delta,poster,neighbours))
        source=dict(log=digest(d/(study+".log")),camera=[digest(p) for p in paths],tag=tag,
                    frames=[digest(p) for p in frames],change=delta,posterChange=poster,bracket=neighbours)
        yield key,frames,d/(key+".mp4"),source


def encode(view,frames,output):
    import imageio_ffmpeg as ff
    tmp=independent(output.with_suffix(".encoding.mp4"),output.parent)
    independent(output,output.parent)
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
            if n in (1,61,COUNT):
                with Image.open(frames[n-1]) as raw:
                    reference=np.asarray(raw.convert("RGB"),dtype=np.int16)
                diff=np.abs(np.frombuffer(data,dtype=np.uint8).reshape(reference.shape)-reference)
                if diff.mean()>4:raise ValueError(("Encoded frame",view,n,diff.mean()))
        if n!=COUNT:raise ValueError("Wrong duration")
    finally:it.close()
    tmp.replace(output)
    return digest(output)


def process(groups,encode_movies=False):
    meta=dict(stills=digest(REVIEW),processor=digest(HERE/"crossing_motion.py"))
    if encode_movies:
        meta["takes"]={}
    else:
        saved=read(MOTION)
        if any(saved[k]!=v for k,v in meta.items()):raise ValueError("Stale movement")
    results={}
    for study in PAIRS:
        for key,frames,output,source in check(study,groups["Tar","Cloud"]):
            if encode_movies:
                print(key,source["change"],source["posterChange"],flush=True)
                sha=encode(key,frames,output)
                meta["takes"][key]=dict(source=source,video=sha)
            else:
                row=saved["takes"][key]
                if row["source"]!=source or digest(output)!=row["video"]:raise ValueError("Stale "+key)
                results[key]=(frames[60],output,row["video"])
    if encode_movies:independent(MOTION,ROOT).write_text(json.dumps(meta,indent=1))
    return results


if __name__=="__main__":
    process(review(),True)
