"""Check the tyres against the same parked cabs with the original wheels."""
import sys
from fleet_check import camera
from sky_perf import MARK,sample as marker_rate
from rim_check import VIEWS,SCENARIO
from rim_project import WORK,MODES,verify
from fleet_perf import measure,results


def reviewed(group):
    # Keep rejected intervals visible and withhold the entire view's median.
    try:
        return marker_rate(group)
    except ValueError as error:
        if str(error)!="Check frame markers":raise
        print("Excluded",group[0][2],error)
        return None


def sample(mode,bench="Bench"):
    return measure(mode,WORK,verify,("quarter","game40","game90","game150"),"rim_perf.ps1","model.json",
                   lambda k,data:camera(k,data,VIEWS),scenario=SCENARIO,bench=bench,frame_sample=reviewed)


def check_sequence(logs):
    # Embedded marker timestamps survive copying the first two timed runs.
    last=""
    for log in logs:
        times=[row[0] for row in MARK.findall(log)]
        if (len(times)!=48 or times[0]<=last or
            any(a>=b for a,b in zip(times,times[1:]))):
            raise ValueError("Check order or overlap of the timed runs")
        last=times[-1]


def compare(control,revised):
    for key in control:
        rows=(control[key],revised[key])
        if any(None in values for values in rows):
            print(key,"no comparison, rejected frame markers",*rows)
            continue
        results({key:control[key]},{key:revised[key]})


def both():
    first,second="BenchTyreFirst","Bench"
    order=((first,"Tyre"),(first,"Control"),(second,"Control"),(second,"Tyre"))
    check_sequence((WORK/bench/mode/(mode+".log")).read_text(encoding="utf-8-sig")
                   for bench,mode in order)
    for bench in (first,second):
        print(bench)
        compare(*(sample(k,bench) for k in MODES[:2]))


if __name__=="__main__":
    if sys.argv[1:]==["--both"]:both()
    elif len(sys.argv)==1:compare(*(sample(k) for k in MODES[:2]))
    else:raise SystemExit("Run without arguments or with --both")
