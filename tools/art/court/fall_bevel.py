"""Test the bevel correction in isolation. These outputs are not part of the handoff."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import WORK,BUILD,SITES,read,digest,independent
import bevel_export as fix

trial=independent(WORK/"Bevel",WORK)
trial.mkdir(exist_ok=True)
fix.BUILD=BUILD
fix.fitted.BUILD=fix.fitted.art.OUT=fix.OUT=trial
index=read(BUILD/"checked.json")
out={}
for name in SITES:
    src=BUILD/(name+".blend")
    if digest(src)!=index[str(src)]:
        raise ValueError(name)
    paths=fix.build(name)
    out[name]=dict(source=digest(src),corrected={k.name:digest(k) for k in paths})
(trial/"verified.json").write_text(json.dumps(out,indent=1))
