"""Keep the checked first take intact while rerunning the same sequence in a fresh process."""
import json,shutil
from patina_check import WORK,STATIC,frames,verify,digest
from patina_project import independent
from gallery import valid

mode="Current"
verify(mode)
src=STATIC/mode
dest=independent(WORK/"First"/mode,WORK)
if dest.exists():raise ValueError("Keep the original take")
take=frames(mode,valid)
paths={p for p,_ in take.values()}|{src/(k+".json") for k in take}
paths.update(src/f for f in ("Current.log","report.sha256","runtime.sha256","script.sha256","views.sha256","sky.sha256"))
dest.mkdir(parents=True)
record={}
for source in sorted(paths):
    out=independent(dest/source.name,dest)
    shutil.copy2(source,out)
    record[out.name]=digest(out)
    if digest(source)!=record[out.name]:raise ValueError(source)
(dest.parent/"original.json").write_text(json.dumps(record,indent=1))
print("Saved first take for the restart check")
