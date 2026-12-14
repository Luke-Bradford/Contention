"""Four synchronised versions of the same move, with an extra camera behind the cab."""
import importlib.util,json
from carrier_project import WORK,HERE,read,digest
from drive_check import pairs
import footboard_project as base

# Isolate the drive checks from the three-shot configuration still used by Footboard.
spec=importlib.util.spec_from_file_location("carrier_movie",HERE/"drive_motion.py")
movie=importlib.util.module_from_spec(spec)
spec.loader.exec_module(movie)
movie.CONFIG=HERE/"carrier_motion.json"
movie.PLAN=read(movie.CONFIG)
movie.LABELS={"Rear":"Rear","Side":"Side","Front":"Approach","Game":"40 m"}
SCRIPT="carrier_drive.ps1"
REPORT=WORK/"motion.json"
if movie.COUNT!=movie.PLAN["frames"] or set(movie.PLAN["poses"])!=set(movie.LABELS):
    raise ValueError("Check take length and cameras")


def sources():
    return dict(cab=digest(WORK/"Current/model.json"),stills=digest(WORK/"review.json"),
                config=digest(movie.CONFIG),processor=digest(HERE/"drive_motion.py"),
                script=digest(HERE/"carrier_motion.py"),prior=digest(base.WORK/"motion.json"))


def verify():
    if read(WORK/"review.json")["models"]["Current"]!=digest(WORK/"Current/model.json"):
        raise ValueError("Review the stills again")
    for view in ("Side","Front","Game"):
        path=f"Motion/{view}/Current/camera.json"
        pairs(read(WORK/path),read(base.WORK/path))


def clips():
    verify()
    record=read(REPORT)
    if any(record[k]!=v for k,v in sources().items()):
        raise ValueError("Recheck moving cab")
    return movie.clips(record,WORK,SCRIPT)


def main():
    verify()
    record=dict(**sources(),takes={})
    for view in movie.LABELS:
        source=movie.check(view,WORK,SCRIPT)
        print(view,source["changed"],source["repeatPixels"],flush=True)
        record["takes"][view]=dict(source=source,movie=movie.encode(view,WORK))
    REPORT.write_text(json.dumps(record,indent=1))


if __name__=="__main__":main()
