"""Fixed-step uncapped timing intervals without movie capture or screenshots."""
from statistics import median
import json,re
from bracken_check import ROOT,HERE,read,digest,validate,camera,series
from satchel_perf import MARK,elapsed

KEYS=("fronds","edp40","edp90","adc40","adc90","heel","path")
ORDER=("TarOut","EdgeOut","EdgeBack","TarBack")


def sample(name,reference):
    mode="Tar" if name.startswith("Tar") else "Edge"
    d=ROOT/"Timing"/name
    log=validate(d,mode,name,"Sun","bracken_perf.ps1")
    result=read(d/"result.json")
    if result["ExitCode"] or "taken with size:" in log or re.search(r"t\.MaxFPS\s+\d+",log,re.I):
        raise ValueError("Unexpected timing conditions")
    points=MARK.findall(log)
    if len(points)!=4*len(KEYS):raise ValueError("Missed interval")
    times={}
    for i,k in enumerate(KEYS):
        batch=points[i*4:i*4+4]
        for j,(_,_,file) in enumerate(batch):
            if file!=k+"_"+str(j):raise ValueError("Order")
            camera(k,read(d/(file+".json")),"Sun",reference[k][1])
        times[k]=elapsed(batch,299+i*270)
    print(name,times)
    return dict(log=digest(d/(name+".log")),timing=times,run=result)


def report(rows):
    if tuple(rows)!=ORDER:raise ValueError("Incomplete paired runs")
    out={}
    for k in KEYS:
        a,b,c,d=[rows[tag]["timing"][k] for tag in ORDER]
        if min(a,b,c,d)<=0:raise ValueError(k)
        out[k]=dict(earlier=round(median((a,d)),3),current=round(median((b,c)),3),
                    changes=[round(b-a,3),round(c-d,3)],baselineSpread=round(abs(a-d),3))
    return out


if __name__=="__main__":
    view=series("Tar","Sun")
    samples={name:sample(name,view) for name in ORDER}
    summary=report(samples)
    print(summary)
    (ROOT/"timing.json").write_text(json.dumps(dict(source=samples,comparison=summary,
        processor=digest(HERE/"bracken_perf.py")),indent=1))
