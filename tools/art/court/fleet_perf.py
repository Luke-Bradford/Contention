"""Uncapped frame markers, no screenshots. Keep comparisons in the same view."""
import re
from statistics import median
from fleet_project import WORK,HERE,MODES,verify,digest,read
from fleet_check import camera,same_camera,SCENARIO,staged
from sky_perf import MARK,sample

ROOT=WORK/"Bench"
POSES=("group","game40","game90")


def measure(mode,work=WORK,check=verify,poses=POSES,script="fleet_perf.ps1",report="fit.json",view=camera,scenario=SCENARIO,bench="Bench",frame_sample=sample):
    check(mode)
    root=work/bench
    d=root/mode
    log=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast",day["cloud"]+" "+day["Village"]["cloud"]]
    if (re.search(staged.ISSUES,log) or scenario not in log or
        "Battle view done:" not in log or "LogExit: Exiting." not in log or
        "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",log)!=lights):
        raise ValueError("Check timing log "+mode)
    if (staged.signature(root,mode,"script")!=digest(HERE/script) or
        staged.signature(root,mode,"inputs")!=digest(work/mode/report) or
        staged.signature(work/"Shots",mode,"report")!=digest(work/mode/report)):
        raise ValueError("Check timing source "+mode)
    stats=read(d/"result.json")
    if stats["ExitCode"]:
        raise ValueError("Exit "+mode)
    print(mode,"peak process MiB",round(stats["PeakMemoryMB"]))
    data={p:[] for p in poses}
    rows=MARK.findall(log)
    if [r[2] for r in rows]!=[f"{p}_{i}_{j}" for i in range(1,4) for p in poses for j in range(4)]:
        raise ValueError("Missing markers")
    for start in range(0,len(rows),4):
        group=rows[start:start+4]
        key=group[0][2].split("_")[0]
        ref=read(work/"Shots"/mode/(key+".json"))
        for _,_,tag in group:
            meta=read(d/(tag+".json"))
            view(key,meta)
            if not same_camera(ref,meta):
                raise ValueError("Check timing camera "+tag)
        data[key].append(frame_sample(group))
    return data


def results(control,individual):
    for p in control:
        before,after=median(control[p]),median(individual[p])
        print(p,*[[round(f,2) for f in d[p]] for d in (control,individual)],
              f"median {before:.2f} -> {after:.2f} fps, {1000/after-1000/before:+.2f} ms")


if __name__=="__main__":
    results(*(measure(k) for k in MODES))
