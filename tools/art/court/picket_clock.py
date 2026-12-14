"""Build separate timing copies using the matched Unreal runtime in Rose/Original."""
import argparse
import shutil
from picket_project import WORK,MODES,read,digest,independent,verify
from rose_project import REFERENCE,CONTROL,paired
from verge_project import copy_files,check_files,PIN

ROOT=WORK/"Timing"


def timing(mode,create=False,full=False):
    if mode not in MODES:
        raise ValueError("Unknown fence comparison")
    verify(mode,full=full)
    paired()
    reference=REFERENCE/"runtime.json"
    runtime=read(reference)
    if set(runtime["signatures"])!=set(PIN) or any(
            digest(CONTROL/key)!=runtime["signatures"][key] for key in PIN):
        raise ValueError("Mismatched build in original house study")
    source=WORK/mode/"Trial"
    base=ROOT/mode
    trial=base/"Trial"
    info=base/"runtime.json"
    if create and not info.exists():
        if (base/"result.json").exists():
            raise ValueError("Preserve previous run")
        if not (base/"copy.json").exists():
            copy_files(source,base,set(PIN))
        # A partial copy may only differ inside the five explicitly pinned files.
        check_files(source,base,set(PIN),"Content/Unused/Clock",True)
        for key in PIN:
            shutil.copyfile(independent(CONTROL/key,CONTROL),independent(trial/key,trial))
        with independent(info,base).open("xb") as f:
            f.write(reference.read_bytes())
    if digest(info)!=digest(reference):
        raise ValueError("Use the same runtime in all fence timing trials")
    check_files(source,base,set(),"Content/Unused/Clock",full)
    print("PASS",mode,"timing runtime",runtime["commit"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=(*MODES,"Both"))
    p.add_argument("--copy",action="store_true")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    for mode in MODES if a.mode=="Both" else [a.mode]:
        timing(mode,a.copy,a.full)
