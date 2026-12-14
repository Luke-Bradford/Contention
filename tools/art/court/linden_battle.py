"""Check the second plot independently, keeping the Rose porch unchanged."""
import numpy as np
from linden_project import BASE,TRIAL,WORK,HERE,MESH,digest,read,verify
from linden_check import geometry
from field_check import signature
from rose_battle import check_run,pairs

POSES=("game40","game90","game150","west","entry","rail","barn","hip","porch",
       "frontSun","railSun","game40Sun")
TARGETS={"west":(530.,534.5,3.7),"entry":(528.228,531.533,1.795),
         "rail":(537.92,536.,3.88),"barn":(545.,526.,2.9),"hip":(534.9,532.7,8.15),
         "porch":(524.,471.5,1.65)}
TARGETS.update(frontSun=TARGETS["west"],railSun=TARGETS["rail"])


def check(valid):
    walls=geometry()
    verify(full=True)
    packages=read(WORK/"packages.json")
    np.testing.assert_allclose(packages["walls_cm"],walls,atol=.01,rtol=0)
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json")
        or len(packages["windows"])!=31 or not packages["bindings"]["nanite"]):
        raise ValueError("Recheck the imported house")
    for key,project in (("Control",BASE),("Linden",TRIAL)):
        check_run(key,project,WORK,HERE/"rose.ps1",mesh=MESH,poses=POSES)
    return pairs(valid,WORK,"Linden",POSES,"porch",targets=TARGETS)


if __name__=="__main__":
    from gallery import valid
    check(valid)
