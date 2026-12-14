"""Check the revised exterior against the same parked cabs with the previous fittings."""
from fleet_check import camera
from nose_check import VIEWS
from nose_project import WORK,MODES,verify
from fleet_perf import measure,results


def sample(mode):
    return measure(mode,WORK,verify,("quarter","game40","game90"),"nose_perf.ps1","model.json",
                   lambda k,data:camera(k,data,VIEWS))


if __name__=="__main__":
    results(*(sample(k) for k in MODES))
