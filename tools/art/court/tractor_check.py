"""Check the farm model, Battle footage, and the separate three-vehicle finish study."""
from dataclasses import asdict
import re
import numpy as np
from tractor_project import (HERE,WORK,TRIAL,BASE,MAP,DRESSING,BUILD,NAME,ASSET,DEST,site,digest,read,verify)
from tractor_slots import material_name,mask_key
from tractor_kit import FARM,EXAMPLES,finish,SLOTS
from allotment_check import AERIAL,frame,match,check_run,signature,GABLE,HIP,project,pixels

RECIPE=HERE/"tractor_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
ROW=WORK/"Row"
STUDY={"Together":"Three","Toolbox":"Blue"}


def pictures():
    return {k:tuple(frame(k,original,WORK,"Tractor",POSES) for original in (False,True)) for k in POSES}


def camera(name,a,b):
    spec=VIEWS[name]
    match(name,a,b,{})
    for record in (a,b):
        actual=[*record["eye_sim_m"],record["eye_z_m"]]
        if len(spec)==3:
            h=int(re.search(r"\d+",name).group(0))
            dx,dy=AERIAL[h]
            target=[spec[0]+dx,spec[1]+dy,h+.1]
        else:
            actual.extend(record[k] for k in ("pitch_deg","yaw_deg","fov_h_deg"))
            target=spec
        np.testing.assert_allclose(actual,target,atol=.003,rtol=0)



def levels(data,records):
    if (data["mesh"]["nanite"] or data["hulls"] or data["mesh"]["slots"]!=list(SLOTS) or
        data["mesh"]["triangles"]!=records[0]["triangles"] or len(records)!=3 or len(data["lods"])!=3):
        raise ValueError("Check import")
    package="/Game/"+ASSET.removeprefix("Content/").removesuffix(".uasset")
    target="/Game/"+DEST.removeprefix("Content/")+"/"
    materials=[material_name(slot,data["chart"]) for slot in SLOTS]
    if (data["mesh"]["asset"]!=package+"."+NAME or
            data["mesh"]["materials"]!=[target+k+"."+k for k in materials]):
        raise ValueError("Check saved bindings")
    previous=40000
    for i,(r,level) in enumerate(zip(records,data["lods"])):
        if (r["lod"]!=i or r["units"]!="metres" or r["pivot_m"]!=[0,0,0] or
            r["name"]!=NAME+(f"_Detail{i}" if i else "") or r["front"]!="+X" or r["finish"]!=asdict(finish(FARM)) or
            r["slots"]!=list(SLOTS) or r["mask"]!=NAME+".png" or not 0<r["triangles"]<previous or
            level!=dict(tris=r["triangles"],uv=2,mapping=[0,1,2]) or
            len(r["contacts_mm"])!=4 or any(not -20<x<0 for x in r["contacts_mm"])):
            raise ValueError("Check detail level "+str(i))
        previous=r["triangles"]
        low,high=r["bounds"]
        np.testing.assert_allclose(np.subtract(high,low),r["size"],atol=.0001,rtol=0)
        if (any(not -2.3<=low[k]<0<high[k]<=2.3 for k in (0,1))
                or not .02<low[2]<.04 or not 2.8<high[2]<2.9):
            raise ValueError("Recheck plot bounds")



def measure(k,cam,current,control):
    delta=np.max(abs(current-control),axis=2)
    full=int((delta>22).sum())
    if k=="shop":
        return {"full":full}
    if len(VIEWS[k])==3:
        # South-facing body. Include the lowest corners of the tyres and beacon.
        points=[project(cam,(218+x,388+y,z)) for x in (-1.13,1.13)
                for y in (-2.14,1.95) for z in (.08,2.92)]
        lo=np.clip(np.floor(np.min(points,axis=0)),0,cam["output_size"]).astype(int)
        hi=np.clip(np.ceil(np.max(points,axis=0)),0,cam["output_size"]).astype(int)
        area=delta[lo[1]:hi[1],lo[0]:hi[0]]
    else:
        area=delta if k=="farm" else delta[135:945,240:1680]
    return dict(full=full,site=int((area>22).sum()))


def validate(k,counts):
    if k=="shop":
        if counts["full"]>2200:
            raise ValueError("Unrelated changes by shop")
        return
    minimum=62 if "150" in k else 170 if "90" in k else 700 if "40" in k else 4500
    if counts["site"]<minimum:
        raise ValueError(("Check changed pixels",k,counts))


def check(valid):
    verify(full=True)
    data=read(WORK/"packages.json")
    if (data["chart"]!=mask_key() or signature(WORK,"","packages")!=digest(WORK/"packages.json")
        or data["site"]!=site(read(BASE/MAP),read(BASE/DRESSING))):
        raise ValueError("Resurvey the farm")
    levels(data,[read(BUILD/(NAME+suffix+".json")) for suffix in ("","_Detail1","_Detail2")])
    for label,project_dir in (("Control",BASE),("Tractor",TRIAL)):
        check_run(label,project_dir,WORK,HERE/"tractor.ps1",mesh=GABLE,additional=(HIP,),poses=POSES)
        log=(WORK/label/(label+".log")).read_text(encoding="utf-8-sig")
        if "Battle tick 1200 hash 74c59d1b4c411375" not in log:
            raise ValueError("Battle reference hash changed")
        if signature(WORK,label,"views")!=digest(RECIPE):
            raise ValueError("Stale cameras")
    paths=pictures()
    for k,pair in paths.items():
        metas=[p.parent/(k+".json") for p in pair]
        cam,other=map(read,metas)
        camera(k,cam,other)
        for path,meta in zip(pair,metas):
            if path.stat().st_mtime_ns<meta.stat().st_mtime_ns:
                raise ValueError("Stale "+k)
            valid(path,(1920,1080))
        if metas[0].stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns:
            raise ValueError("Reimported after capture")
        counts=measure(k,cam,*map(pixels,pair))
        print(k,counts)
        validate(k,counts)
        if k=="returning":
            again=max(float(np.max(abs(pixels(a)-pixels(b)),axis=2).mean()) for a,b in zip(pair,paths["bonnet"]))
            print("Return difference",again)
            if again>6.0:
                raise ValueError("Farm tractor changed on camera return")
    return paths



def row(valid):
    report=read(ROW/"row.json")
    if (report["source"]!=digest(BUILD/"checked.json") or report["script"]!=digest(HERE/"tractor_row.py")
            or report["choices"]!=[asdict(finish(k)) for k in EXAMPLES]):
        raise ValueError("Stale lineup")
    pairs={}
    for label,name in STUDY.items():
        pair=tuple(ROW/(k+name+".png") for k in ("Varied","Repeat"))
        for path in pair:
            valid(path,(1920,1080))
            if digest(path)!=report["pics"][path.name]:
                raise ValueError("Recheck "+path.name)
        n=int((np.max(abs(pixels(pair[0])-pixels(pair[1])),axis=2)>22).sum())
        if not 18000<n<1300000:
            raise ValueError((name,n))
        print(name,n)
        pairs[label]=pair
    return pairs


def cards(valid,image):
    pairs=check(valid)
    studio=row(valid)
    def pair(name,note,poses):
        return dict(name=name,note=note,source="Unreal · private Battle map",
                    primary="Revised",baseline="Original",
                    views={label:image(pairs[key][0]) for label,key in poses.items()},
                    installed={label:image(pairs[key][1]) for label,key in poses.items()})
    return [
        dict(name="Three tractors",note="Compare three copies of one tractor. Each vehicle keeps its own paint, repairs and fittings. Look for the roof beacon, the blue tractor’s hatch and toolbox and the weights below the grille. Only the red tractor is in the private Battle map.",
             source="Blender · variation study",primary="By vehicle",baseline="Identical",
             views={k:image(v[0]) for k,v in studio.items()},installed={k:image(v[1]) for k,v in studio.items()}),
        pair("Farm tractor","The same farmyard before and after replacing the tractor. Look at the repaired bonnet, glass cab and wheel arches. The covered trailer stays in place.",
             {"Front":"bonnet","Other side":"east","Profile":"side","Behind":"rear",
              "Yard":"yard","From trailer":"farm","Front in sun":"bonnetSun"}),
        pair("Tractor details","Check the slatted grille, the seat through the glass and the steps beside the rear tyre. Compare the shadows over the cab and rims in low sun.",
             {"Grille":"grille","Cab":"seat","Tread":"tread","Steps":"step","Roof":"roof",
              "Side in sun":"sideSun","Rear in sun":"rearSun","Cab in sun":"seatSun"}),
        pair("Tractor at height","Follow the pale roof beside the trailer as the camera rises. These are the game camera presets. The farm vehicle is a parked prop.",
             {"40 m":"game40","90 m":"game90","150 m":"game150","40 m in sun":"game40Sun","90 m in sun":"game90Sun"})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
    row(valid)
