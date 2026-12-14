"""Finish the shop stencil on the three matched parked cabs, without a new material slot."""
from pathlib import Path
import json,shutil,sys
from footboard_project import WORK,HERE,PAINT,PARKED,independent,digest,read,verify,signatures


def ink(code):
    # The two loops on a stock 3 looked like an 8 in the small door panel.
    # End the three strokes at different lengths. Keep both lobes open to the left.
    source="return max(d,min(-.19-u.x,.29-abs(u.y)));"
    replacement="""float tip=lerp(-.24,-.045,smoothstep(.11,.30,abs(v.y-.02)));
                tip=lerp(tip,-.18,smoothstep(.57,.73,abs(v.y)));
                return max(d,tip-v.x+.145);"""
    if code.count(source)!=1:raise ValueError("Check stencil base")
    return code.replace(source,replacement)


def stamp():
    return dict(script=digest(HERE/"footboard_print.py"),master=digest(HERE/"footboard_press.py"))


def save(mode):
    folder=WORK/mode
    file=independent(folder/"model.json",folder)
    doc=read(file)
    if mode not in PARKED or "press" in doc or doc["inputs"]!=signatures():raise ValueError(mode)
    before=doc["files"][PAINT]
    after=digest(independent(folder/"Trial"/PAINT,folder/"Trial"))
    if before==after:raise ValueError("Master unchanged")
    doc.update(press=stamp(),unprinted=before)
    doc["files"][PAINT]=after
    file.write_text(json.dumps(doc,indent=1))


def transfer():
    verify("Tyre")
    source=WORK/"Tyre"
    doc=read(source/"model.json")
    if doc["press"]!=stamp():raise ValueError("Inspect plate")
    for mode in PARKED[1:]:
        verify(mode)
        folder=WORK/mode
        current=read(folder/"model.json")
        if "press" in current:
            if current["files"]!=doc["files"] or current["press"]!=doc["press"]:raise ValueError(mode)
            continue
        if current["files"][PAINT]!=doc["unprinted"]:raise ValueError("Check previous master")
        dst=independent(folder/"Trial"/PAINT,folder/"Trial")
        shutil.copyfile(source/"Trial"/PAINT,dst)
        save(mode)
        verify(mode)


if __name__=="__main__":transfer()
