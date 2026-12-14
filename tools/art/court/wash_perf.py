"""Read the six actual resident masks and uncapped warm view samples from Unreal."""
import json,re,statistics
from sky_perf import MARK,sample
from wash_project import HERE,WORK,MODES,MASKS,verify,read,digest
from pigment_project import WORK as PIGMENT,verify as live,sources
from patina_check import check_camera,BAD,SCENARIO

TEXTURE=re.compile(r"(\d+)x(\d+) \(\d+ KB, [^)]*\), (\d+)x(\d+) \((\d+) KB\), ([^,]+), [^,]+, ([^,]+),")
VIEWS=("game40","game90","game150","corner")


def residency(log,scale):
    targets={"/Game/"+key[8:-7]:key for key in MASKS}
    data={}
    for x,y,w,h,kb,fmt,path in TEXTURE.findall(log):
        name=path.strip().split(".")[0]
        if name not in targets:continue
        if name in data or int(kb)<=0:raise ValueError("Unexpected texture "+name)
        factor=scale[targets[name]] if isinstance(scale,dict) else scale
        if list(map(int,(x,y,w,h)))!=[4096//factor,2048//factor]*2:raise ValueError(("Wrong dimensions",name,w,h))
        data[name]=dict(format=fmt,residentKiB=int(kb))
    if set(data)!=set(targets):raise ValueError(("Incomplete texture report",set(targets)-set(data)))
    return dict(textures=data,totalKiB=sum(row["residentKiB"] for row in data.values()))


def profile(mode):
    root=PIGMENT if mode=="Live" else WORK
    if mode=="Live":
        live(mode)
        scale={k:MODES[src][1] for k,src in sources(read(root/mode/"scale.json")["scale"]).items()}
    else:
        verify(mode)
        scale=MODES[mode][1]
    folder=root/"Timing"/mode
    for key,path in (("script",HERE/"wash_perf.ps1"),("views",HERE/"patina_views.json"),
                     ("inputs",root/mode/"bindings.json")):
        if (folder/(key+".sha256")).read_text(encoding="utf-8-sig").strip().lower()!=digest(path):
            raise ValueError("Stale timing "+key)
    path=folder/(mode+".log")
    log=path.read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or SCENARIO not in log or "-UseFixedTimeStep" in log or
        "-NoTextureStreaming" not in log or "Battle view done:" not in log or
        "taken with size:" in log or "LogExit: Exiting." not in log or "usage: Contention." in log):
        raise ValueError("Inspect timing log")
    marks=MARK.findall(log)
    if len(marks)!=3*len(VIEWS)*4:raise ValueError("Timing schedule")
    result=residency(log,scale)
    result["ms"]={}
    result["source"]=digest(path)
    for i in range(1,4):
        for pose in VIEWS:
            group,marks=marks[:4],marks[4:]
            for j,(_,_,name) in enumerate(group):
                if name!=f"{pose}_{i}_{j}":raise ValueError(name)
                check_camera("whole_"+pose,read(folder/(name+".json")))
            result["ms"].setdefault(pose,[]).append(round(1000/sample(group),3))
    result["median"]={k:statistics.median(times) for k,times in result["ms"].items()}
    (folder/"summary.json").write_text(json.dumps(result,indent=1))
    print(mode,result["totalKiB"],"KiB",result["ms"],result["median"])


if __name__=="__main__":
    import sys
    for name in sys.argv[1:]:profile(name)
