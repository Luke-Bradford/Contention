"""Timing on the same Battle map. Change just one light transport package."""
from statistics import median
import argparse,re,shutil
from motor_project import WORK,HERE,ASSET,COPY,SOURCE,independent,copy_files,check_files,verify,read,digest
from motor_check import ROOT as CAPTURES,MODES,camera,BAD
from sky_perf import MARK,sample
from field_check import signature

ROOT=WORK/"Bench"
TRIAL=ROOT/"Trial"
POSES=("game40","game90","game150")


def check(mode):
    expected=read(CAPTURES/mode/"files.json")
    if any(digest(independent(TRIAL/k,TRIAL))!=sha for k,sha in expected.items()):
        raise ValueError("Timing inputs changed")


def stage(mode):
    verify(mode="Motor")
    if not (ROOT/"copy.json").exists():
        copy_files(COPY,ROOT,{ASSET})
    check_files(COPY,ROOT,{ASSET},"Content/Bench/Field/Timing",False)
    target=independent(TRIAL/ASSET,TRIAL)
    if digest(target) not in [read(CAPTURES/k/"files.json")[ASSET] for k in MODES]:
        raise ValueError("Check body before staging")
    shutil.copyfile((SOURCE if mode=="Control" else COPY)/ASSET,target)
    check(mode)


def measure(mode):
    d=ROOT/mode
    log=(d/(mode+".log")).read_text(encoding="utf-8-sig")
    if (re.search(BAD,log) or "Battle view done:" not in log or "LogExit: Exiting." not in log or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log or
        "Battle view: vehicle adc_ltv drawn with its hull" not in log or
        "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I) or
        "s: Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45" not in log):
        raise ValueError("Check timing log "+mode)
    if (signature(ROOT,mode,"script")!=digest(HERE/"motor_perf.ps1") or
        signature(ROOT,mode,"inputs")!=digest(CAPTURES/mode/"files.json")):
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
        ref=read(CAPTURES/mode/(key+".json"))
        for _,_,tag in group:
            camera(key,ref,read(d/(tag+".json")))
        data[key].append(sample(group))
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",choices=MODES)
    parser.add_argument("--check",choices=MODES)
    a=parser.parse_args()
    if a.stage:
        stage(a.stage)
    elif a.check:
        check(a.check)
    else:
        control,motor=[measure(k) for k in MODES]
        for p in POSES:
            old,new=median(control[p]),median(motor[p])
            print(p,*[[round(f,2) for f in d[p]] for d in (control,motor)],
                  f"median {old:.2f} -> {new:.2f} fps, {1000/new-1000/old:+.2f} ms")
