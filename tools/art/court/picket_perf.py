"""Compare the two village runs without a frame cap or screenshot stalls."""
import re
from statistics import median
from picket_project import MODES,WORK,HERE,read,digest
from picket_clock import timing
from picket_check import camera,BAD,model
from sky_perf import MARK,sample
from field_check import signature

ROOT=WORK/"Timing"
POSES=("game40","game90","game150")


def measure(mode):
    timing(mode,full=True)
    d=ROOT/mode
    day=read(HERE/"daylight.json")
    rig=day["cloud"]+" "+day["Village"]["cloud"]
    log=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "Battle view done:" not in log or "LogExit: Exiting." not in log or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log or
        "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey), 197 fence panels" not in log or
        "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I) or
        "s: Contention.LightRig "+rig not in log):
        raise ValueError("Check timing log "+mode)
    if (signature(ROOT,mode,"script")!=digest(HERE/"picket_perf.ps1") or
        signature(ROOT,mode,"runtime")!=digest(d/"runtime.json") or
        mode=="Timber" and signature(ROOT,mode,"packages")!=digest(WORK/mode/"packages.json") or
        signature(ROOT,mode,"inputs")!=digest(WORK/mode/"files.json")):
        raise ValueError("Recapture "+mode)
    stats=read(d/"result.json")
    if stats["ExitCode"]:
        raise ValueError("Game exit")
    print(mode,"peak process MiB",round(stats["PeakMemoryMB"]))
    data={p:[] for p in POSES}
    rows=MARK.findall(log)
    if [r[2] for r in rows]!=[f"{p}_{i}_{j}" for i in range(1,4) for p in POSES for j in range(4)]:
        raise ValueError("Missing markers")
    for start in range(0,len(rows),4):
        group=rows[start:start+4]
        key=group[0][2].split("_")[0]
        ref=read(WORK/mode/(key+".json"))
        for _,_,tag in group:
            camera(key,ref,read(d/(tag+".json")))
        data[key].append(sample(group))
    return data


if __name__=="__main__":
    model()
    base,revised=[measure(m) for m in MODES]
    for p in POSES:
        old,new=median(base[p]),median(revised[p])
        print(p,*[[round(f,2) for f in d[p]] for d in (base,revised)],
              f"median {old:.2f} -> {new:.2f} fps, {1000/new-1000/old:+.2f} ms")
