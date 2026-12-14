"""Validate uncapped original and revised Battle runs against the saved camera records."""
import re
from statistics import median
from field_check import signature
from sky_perf import MARK,sample
from front_check import BAD
from reveal_project import WORK,HERE,read,digest,verify
from reveal_battle import TARGETS,match

ROOT=WORK/"Timing"
POSES=("game40","game90","game150","face")


def measure(mode):
    d=ROOT/mode
    day=read(HERE/"daylight.json")
    rig=day["cloud"]+" "+day["Village"]["cloud"]
    log=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "Battle view done:" not in log or "LogExit: Exiting." not in log
        or "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log
        or "Map view: props 45 (45 dressed, 5 of them civilian cars, 0 grey), 197 fence panels" not in log
        or any(f"building village_house_{k} (house_rendered, 2 floors, state 0): run-20 model" not in log for k in (4,5))
        or "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I)
        or "s: Contention.LightRig "+rig not in log or read(d/"result.json")["ExitCode"]):
        raise ValueError("Check uncapped material timing run "+mode)
    for label,path in (("packages",WORK/"packages.json"),("inputs",WORK/mode/"files.json"),
                       ("script",HERE/"reveal_perf.ps1")):
        if signature(ROOT,mode,label)!=digest(path):
            raise ValueError("Recheck timing input "+label)
    rows=MARK.findall(log)
    if [r[2] for r in rows]!=[f"{p}_{i}_{j}" for i in range(1,4) for p in POSES for j in range(4)]:
        raise ValueError("Incomplete marker sequence")
    data={p:[] for p in POSES}
    for start in range(0,len(rows),4):
        group=rows[start:start+4]
        key=group[0][2].split("_")[0]
        ref=read(WORK/mode/(key+".json"))
        for _,_,tag in group:
            match(key,ref,read(d/(tag+".json")),targets=TARGETS)
        data[key].append(1000/sample(group))
    return data


if __name__=="__main__":
    verify(full=True)
    a,b=map(measure,("Control","Reveal"))
    for pose in POSES:
        old,new=median(a[pose]),median(b[pose])
        print(pose,*[[round(x,2) for x in row[pose]] for row in (a,b)],
              f"median {old:.2f} -> {new:.2f}, {new-old:+.2f} ms")
