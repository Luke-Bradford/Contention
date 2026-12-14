"""Asymmetric wall-line bounds for the private Battle house on the saloon plot."""
from hashlib import sha1
import json
import subprocess
from rose_project import SITE,WORK,BUILD,NAME,TRIAL,read,digest,HERE

REV="bcad17c13deaddd2789d6189f632bf97ec242de1"
PIN={"asset_import.py":"fb6f137a0fc373178a8275db0b7248e612e404e6",
     "asset_import_rules.py":"66f0c8768a979ee120ae09d5aecc419b71976b8d"}
IMPORTER=WORK/"Importer"


def centroid(polygon):
    pairs=list(zip(polygon,polygon[1:]+polygon[:1]))
    cross=[p[0]*q[1]-p[1]*q[0] for p,q in pairs]
    if len(polygon)<3 or abs(sum(cross))<.001:
        raise ValueError("Degenerate area")
    return [sum((a[i]+b[i])*s for (a,b),s in zip(pairs,cross))/(3*sum(cross)) for i in range(2)]


def corners(polygon,pivot):
    if len(pivot)!=2 or not all(abs(a-b)<.0001 for a,b in zip(centroid(polygon),pivot)):
        raise ValueError("Use area centroid as pivot")
    # Import maps north to negative Unreal Y. The extrema cannot be inferred
    # from the total lengths alone on a plot with a shorter eastern wing.
    coords=[((x-pivot[0])*100,(pivot[1]-y)*100) for x,y in polygon]
    return [[round(f(a),5) for a in zip(*coords)]+[0.] for f in (min,max)]


def check_importer(create=False):
    if create:
        IMPORTER.mkdir(exist_ok=True,parents=True)
    sources={}
    for filename,sha in PIN.items():
        path=IMPORTER/filename
        if not path.exists() and create:
            code=subprocess.check_output(["git","show",REV+":tools/unreal/"+filename],cwd=HERE.parents[2])
        else:
            code=path.read_bytes()
        if sha1(b"blob "+str(len(code)).encode()+b"\0"+code).hexdigest()!=sha:
            raise ValueError("Check pinned importer "+filename)
        if not path.exists():
            with path.open("xb") as f:
                f.write(code)
        sources[str(path)]=digest(path)
    return sources


def handoff(record):
    target=TRIAL/"data/maps/greybox_01/map.json"
    polygon=next(b["polygon"] for b in read(target)["features"] if b["id"]==SITE)
    if record["polygon_map_m"]!=polygon or record["building_id"]!=SITE:
        raise ValueError("Wrong survey for this building")
    walls=corners(polygon,record["centroid_map_m"])
    lo,hi=record["bounds"]
    if not all(abs((hi[i]-lo[i])-record["size"][i])<.001 for i in range(3)):
        raise ValueError("Inconsistent output bounds")
    if "footprint_m" in record:
        raise ValueError("A centred footprint cannot encode this L-shaped house")
    return record,walls


if __name__=="__main__":
    sources=check_importer(True)
    import sys
    sys.path.insert(0,str(IMPORTER))
    import asset_import_rules as rules
    record,expected=handoff(read(BUILD/(NAME+".json")))
    symmetric=rules.footprint_sockets_cm(dict(record,footprint_m=[20,8]))
    errors=[round(abs(a-b),3) for p,q in zip(expected,symmetric) for a,b in zip(p,q)]
    if max(errors)<=25:
        raise ValueError("Review centred footprint assumption")
    rules.check_record(record)
    (WORK/"placement.json").write_text(json.dumps(dict(rev=REV,sources=sources,walls_cm=expected,
        centred_cm=symmetric,offsets_cm=errors,record=digest(BUILD/(NAME+".json"))),indent=1))
    print("PASS actual local corners",expected,"centred errors cm",errors)
