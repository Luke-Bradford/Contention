"""Verify individually addressed glass, common shell and matched Cycles comparisons."""
from pathlib import Path
import numpy as np
from PIL import Image
from rose_project import BUILD,HERE,WORK,NAME,SURVEY,read,digest
from rose_glass import register,locate,area,pieces,silhouette
from rose_roof import assemble

OUT=WORK/"Lights"
CHANGES={"Clear":{},"Star":{"33.1":1},"Lost":{"33.1":3},"Pair":{"33.1":3,"33.0":2},
         "High":{"38.1":2},"Corner":{"50.0":3},"Two":{"33.1":3,"38.1":2}}
VIEWS={"Low":["Clear","Original","Star","Lost","Pair","Reset"],"Top":["Clear","High"],
       "West":["Clear","Corner"],"Both":["Clear","Lost","High","Two"]}


def assets():
    mark=read(OUT/"parts.json")
    required=[HERE/name for name in ("rose_glass.py","rose_panel.py","rose_parts.py")]+[BUILD/"checked.json"]
    if mark["sources"]!={str(p):digest(p) for p in required}:
        raise ValueError("Stale glazing code or parent asset")
    files=["SM_Rose_"+key+ext for key in (*CHANGES,"Fixed") for ext in (".fbx",".blend",".json")]
    if mark["files"]!={k:digest(OUT/k) for k in files}:
        raise ValueError("Reopen and check all eight exported meshes")
    part={k:read(OUT/("SM_Rose_"+k+".json")) for k in (*CHANGES,"Fixed")}
    fixed=part["Fixed"]
    base=part["Clear"]
    master=read(BUILD/(NAME+".json"))
    ids={f"{k}.{i}" for k,w in master["openings"].items() for i in range(w["lights"])}
    if (fixed["protected"]!=mark["protected"] or fixed["parent"]!=digest(BUILD/(NAME+".fbx"))
        or fixed["triangles"]!=mark["protected"]["triangles"] or len(ids)!=75 or set(base["parts"])!=ids
        or base["triangles"]!=2*len(ids) or fixed["triangles"]+base["triangles"]!=master["triangles"]):
        raise ValueError("Check the partition of glass and masonry")
    for key,changes in CHANGES.items():
        data=part[key]
        if (set(data["parts"])!=ids or {k:v["stage"] for k,v in data["state"].items()}!=changes
            or data["missing"].keys()!=changes.keys() or any(not 0<x<1 for x in data["missing"].values())
            or {k for k in ids if data["parts"][k]!=base["parts"][k]}!=changes.keys()):
            raise ValueError("Unexpected glass change "+key)
    for split,combined,pane in (("Lost","Pair","33.1"),("Lost","Two","33.1"),("High","Two","38.1")):
        if part[split]["parts"][pane]!=part[combined]["parts"][pane]:
            raise ValueError("Cumulative change replaced an existing detail")
    if (part["Star"]["state"]["33.1"]["uv"]!=part["Lost"]["state"]["33.1"]["uv"] or
        part["Star"]["missing"]["33.1"]>=part["Lost"]["missing"]["33.1"]):
        raise ValueError("Loss should grow at the same location")
    print("PASS 75 independent sheets, 7 glazing sets and common shell")


def contacts():
    """Probe every surveyed pane independently of the seven hand-picked examples."""
    model=assemble(read(SURVEY/"walls.json"))
    panes=register(model)
    rng=np.random.default_rng(383127)
    normals=set()
    checks=0
    for key,group in panes.items():
        normals.add(tuple(model.rows[model.panes[key]["wall"]]["normal"]))
        for pane in group:
            for u,v in rng.uniform(.016,.984,(12,2)):
                if (locate(panes,pane.at(u,v))!=(pane,round(u,5),round(v,5))
                    or locate(panes,pane.at(u,v,.01)) is not None):
                    raise ValueError("Ambiguous glass contact")
                prior=0
                for stage in (1,2,3):
                    ring=silhouette(model.doc["address"],pane,round(u,5),round(v,5),stage)
                    loss=area([j for _,j in ring])
                    rest=sum(area(t) for t in pieces(ring))
                    if not prior<loss<1 or abs(loss+rest-1)>1.e-8:
                        raise ValueError("Invalid contour at opening "+str(key))
                    prior=loss
                    checks+=1
    if len(normals)!=4 or checks!=2700:
        raise ValueError("Missing wall or sheet")
    print("PASS 900 sampled points, 3 stages each across four wall directions")


def check(valid):
    assets()
    contacts()
    common=dict(seed=413,samples=20,parts=digest(OUT/"parts.json"),view=digest(HERE/"rose_views.py"),
                sky=digest(HERE/"rose_render.py"))
    result={}
    for pose,states in VIEWS.items():
        camera=None
        for state in states:
            name=pose+"_"+state
            path=OUT/(name+".png")
            row=read(path.with_suffix(".json"))
            params={k:row[k] for k in ("eye","target","focal")}
            if camera is None:
                camera=params
            if row!=dict(**camera,**common,state=state,frame=digest(path)):
                raise ValueError("Inconsistent image, camera, model or light for "+name)
            valid(path,(1920,1080))
            result[name]=path
            with Image.open(path) as im:
                photo=np.asarray(im,dtype=np.int16)[:,:,:3]
            if state=="Clear":
                base=photo
                continue
            diff=np.max(np.abs(photo-base),axis=2)
            if state in ("Original","Reset"):
                if diff.max()>2 or diff.mean()>.1:
                    raise ValueError("The intact glass no longer matches "+name)
                print(name,"maximum channel difference",diff.max())
                continue
            mask=diff>22
            total=int(mask.sum())
            if total<100:
                raise ValueError("Expected visible glass change for "+name)
            if pose=="Both":
                upper=int(mask[60:510,360:915].sum())
                lower=int(mask[610:1020,930:1440].sum())
                if ((upper>100)!=(state in ("High","Two")) or (lower>100)!=(state in ("Lost","Two"))
                    or total-upper-lower>100):
                    raise ValueError(f"Inspect {name} changed pixels {upper}, {lower} of {total}")
                print(name,"upper",upper,"lower",lower,"other",total-upper-lower)
    print("PASS",len(result),"matched Cycles frames")
    return result


if __name__=="__main__":
    from gallery import valid
    check(valid)
