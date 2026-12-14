"""Read role 2's own cloth charts using the same measurements as the original bag."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from twill_survey import ART,ROOT,boxes

if __name__=="__main__":
    report=[boxes(ART/f"soldier_edp_2{suffix}.fbx") for suffix in ("","_lod1","_lod2")]
    out=ROOT.parent/"Satchel"
    out.mkdir(exist_ok=True)
    (out/"survey.json").write_text(json.dumps(report,indent=1))
