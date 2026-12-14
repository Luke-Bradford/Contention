"""Compare settled, screenshot-free live tram views on matching maps and binaries."""
import re
from datetime import datetime
from statistics import median
from sky_check import key, camera, BAD, WORK, HERE, MODES, LOOKS, digest, read, signature

ROOT=WORK/"Timing"
POSES=("game40","gardens90","district150")
MARK=re.compile(r"^\[([0-9.:*-]+)\]\[\s*(\d+)\]LogContention: Display: Contention.CameraWrite: [^\r\n]+/(\w+)\.json ",re.M)


def sample(group):
    times=[datetime.strptime(t,"%Y.%m.%d-%H.%M.%S:%f") for t,_,_ in group]
    span=(times[-1]-times[0]).total_seconds()
    frames=[int(f) for _,f,_ in group]
    counts=[(b-a)%1000 for a,b in zip(frames,frames[1:])]
    if len(group)!=4 or any(not .0<n<800 for n in counts) or any(
            abs((b-a).total_seconds()-2)>.12 for a,b in zip(times,times[1:])):
        raise ValueError("Check frame markers")
    return sum(counts)/span


def measure(mode):
    root=ROOT/mode
    log=(root/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "Battle view done:" not in log or "LogExit: Exiting." not in log or
        "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I) or
        "s: Contention.LightRig "+LOOKS["cloud"]+" "+LOOKS["City"]["cloud"] not in log):
        raise ValueError("Check timing log "+mode)
    if signature(ROOT,mode,"script")!=digest(HERE/"sky_perf.ps1") or any(
        signature(ROOT,mode,k)!=signature(WORK,mode,k) for k in ("runtime","map","settings")):
        raise ValueError("Recapture "+mode)
    result=read(root/"result.json")
    if result["ExitCode"]:
        raise ValueError("Camera run failed")
    print(mode,"peak process MB",round(result["PeakMemoryMB"]))
    rows=MARK.findall(log)
    expected=[f"{p}_{i}_{j}" for i in range(1,4) for p in POSES for j in range(4)]
    if [r[2] for r in rows]!=expected:
        raise ValueError("Unexpected sequence")
    data={p:[] for p in POSES}
    for idx in range(0,len(rows),4):
        group=rows[idx:idx+4]
        p=group[0][2].split("_")[0]
        for _,_,tag in group:
            camera(read(WORK/mode/f"cloud_{p}.json"),read(root/(tag+".json")),"City","cloud",key(p))
        data[p].append(sample(group))
    return data


if __name__=="__main__":
    control,blocks=[measure(m) for m in MODES]
    for p in POSES:
        a,b=median(control[p]),median(blocks[p])
        print(p,*[[round(x,2) for x in d[p]] for d in (control,blocks)],
              f"medians {a:.2f} -> {b:.2f} fps, {(b/a-1):+.1%}, {1000/b-1000/a:+.2f} ms")
