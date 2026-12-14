"""Publish the suspension trials without replacing earlier Battle footage."""
from hashlib import sha256
import json
import math
import subprocess

from gallery import COURT, SITE, refresh_review, update, read
from suspension import RIDES, crossing

OUT=COURT/"Field/Prototype"
TITLE="Starting and stopping"
MANIFEST=OUT/"published.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(name,first,count,size,fps,*,root=OUT,scene=None):
    import imageio_ffmpeg as ff
    from PIL import Image
    import numpy as np
    folder=root/name
    frames=[folder/f"Frame{i:04}.png" for i in range(first,first+count)]
    if set(frames)!=set(folder.glob("Frame*.png")):
        raise ValueError("Incomplete take "+name)
    # Reject stale frames if the last run was interrupted.
    scene=scene or root/(name+"-ride.blend")
    if min(p.stat().st_mtime_ns for p in frames)<scene.stat().st_mtime_ns:
        raise ValueError("Stale frames "+name)
    dest=root/(name+".mp4")
    stage=root/(name+".partial.mp4")
    subprocess.run([ff.get_ffmpeg_exe(),"-nostdin","-loglevel","error","-y","-framerate",str(fps),
                    "-start_number",str(first),"-i",str(folder/"Frame%04d.png"),"-an",
                    "-c:v","libx264","-crf","14","-pix_fmt","yuv420p","-threads","4",
                    "-g",str(fps),"-movflags","+faststart",str(stage)],check=True)
    stream=ff.read_frames(str(stage),output_params=["-threads","2"])
    try:
        info=next(stream)
        if tuple(info["size"])!=size or info["fps"]!=fps or abs(info["duration"]-count/fps)>.01:
            raise ValueError(info)
        for i,(raw,path) in enumerate(zip(stream,frames,strict=True)):
            if i in (0,count//2,count-1):
                with Image.open(path) as im:
                    source=np.asarray(im.convert("RGB"),dtype=np.int16)
                if np.abs(source.ravel()-np.frombuffer(raw,dtype=np.uint8)).mean()>4:
                    raise ValueError("Encoded frame mismatch "+path.name)
    finally:
        stream.close()
    stage.replace(dest)
    return dest


def record():
    files=[]
    report={}
    for team,ride in RIDES.items():
        folder=OUT/team
        data=read(folder/"motion.json")
        if data["frames"]!=[list(x) for x in crossing(ride,data["base"])]:
            raise ValueError("Motion changed "+team)
        angles=[math.degrees(f[2]) for f in data["frames"]]
        gaps=[abs(v) for pair in data["contact"] for v in pair]
        if len(gaps)!=4 or max(gaps)>.005:
            raise ValueError("Tyre gap "+team)
        report[team]=dict(low=min(angles),high=max(angles),gap_mm=max(gaps)*1000)
        files.extend([folder/"motion.json",OUT/(team+"-ride.blend"),folder/"Frame0105.png",
                      encode(team,1,180,(1024,576),30)])
    update(MANIFEST,json.dumps(dict(rides=report,files={p.relative_to(OUT).as_posix():digest(p) for p in files}),indent=1).encode())
    print(report)


def cards(image,folder):
    report=read(MANIFEST)
    for name,h in report["files"].items():
        if digest(OUT/name)!=h:
            raise ValueError("Changed take "+name)
    def movie(name):
        path=OUT/(name+".mp4")
        h=report["files"][path.name]
        target="media/"+h[:24]+".mp4"
        if not (folder/target).exists():
            update(folder/target,path.read_bytes())
        if digest(folder/target)!=h:
            raise ValueError(target)
        return target
    moving=dict(name=TITLE,source="Blender · suspension trial",
                views={team.upper():image(OUT/team/"Frame0105.png") for team in RIDES},
                clips={team.upper():movie(team) for team in RIDES},
                note="Play the six-second drive. Watch the gap above each wheel as the body lifts, brakes at three seconds and settles. The EDP suspension has more travel. Both use a staged ten-metre path.")
    return moving


def install(doc,item):
    if item["name"]!=TITLE or tuple(item["clips"])!=("ADC","EDP"):
        raise ValueError("Incomplete suspension trial")
    rows=doc["review"]["units"]
    rows[:]=[r for r in rows if r["name"]!=TITLE]
    # Keep the existing infantry refreshers' prefix and put the drive next to its fleet.
    start=next((i for i,r in enumerate(rows) if r["name"]=="Three transports"),len(rows))
    rows.insert(start,item)


if __name__=="__main__":
    record()
    refresh_review(SITE,lambda doc,image:install(doc,cards(image,SITE)))
