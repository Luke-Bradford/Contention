"""Same pivot, data and material order as the detailed garden. Write into a separate trial."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frontage_project import WORK,NAMES,BUILD,digest,read
from frontage_distance import compact
import frontage_export as source


def main():
    target=WORK/"Distance/Build"
    target.mkdir(exist_ok=True,parents=True)
    source.BUILD=source.art.OUT=target
    source.garden=compact
    files=[HERE/"frontage_distance.py",HERE/"frontage_low.py",BUILD/"checked.json"]
    for p,sha in read(BUILD/"checked.json").items():
        if digest(Path(p))!=sha:
            raise ValueError(p)
    for rec,name in zip(read(WORK/"survey.json")["houses"],NAMES,strict=True):
        files+=source.export(rec,name)
        close=read(BUILD/(name+".json"))
        far=read(target/(name+".json"))
        if (any(close[k]!=far[k] for k in ("slots","pivot_m","gate","address"))
            or far["triangles"]>=close["triangles"]*.2):
            raise ValueError("Check reduced geometry "+name)
        print(name,far["triangles"],"of",close["triangles"])
    (target/"checked.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


if __name__=="__main__":
    main()
