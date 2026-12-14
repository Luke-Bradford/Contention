"""Signed per-run packages, actual camera settings and independent roof changes in Battle."""
from pathlib import Path
import json,re
import numpy as np
from pantile_project import (HERE,BASE,TRIAL,BARN,BUILD,WORK,read,digest,STATES,checked)
from pantile_kit import CONTENTS,SITES,CREST,C,S,pieces
from apron_check import GABLE,HIP,check_run,match,frame,signature,project,pixels,AERIAL

RECIPE=HERE/"pantile_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
SETS=("Control",*STATES)
AREAS=("north","court","game40","game90","game150","game40Sun")


def photo(state,k):
    return frame(k,state=="Control",WORK,state,POSES)


def camera(k,cam,other):
    match(k,cam,other,{})
    spec=VIEWS[k]
    if len(spec)==3:
        h=int(re.search(r"\d+",k).group())
        dx,dy=AERIAL[h]
        spec=(spec[0]+dx,spec[1]+dy,h+.1,cam["pitch_deg"],36,50)
    result=[*cam["eye_sim_m"],cam["eye_z_m"],cam["pitch_deg"],cam["yaw_deg"],cam["fov_h_deg"]]
    np.testing.assert_allclose(result,spec,atol=.003,rtol=0)


def evidence(records,source,original_triangles=24806):
    before=records["original"]
    if not before["nanite"] or before["levels"][0]["triangles"]!=original_triangles or len(before["slots"])!=8:
        raise ValueError("Check original roof")
    cells=tuple(pieces())
    if source["tiles"]!=len(cells):
        raise ValueError("Rebuild tile manifest")
    counts={}
    for key,meta in records["states"].items():
        want=source["states"][key]
        if (meta["hulls"] or not meta["nanite"] or len(meta["levels"])!=3 or
                meta["slots"]!=dict(before["slots"],ClayTile=records["material"])):
            raise ValueError("Recheck game bindings")
        counts[key]=[]
        for i,(got,lod) in enumerate(zip(meta["levels"],want["levels"],strict=True)):
            if (got["uv"]<2 or got["triangles"]!=lod["triangles"] or
                lod["unchanged"]!=source["states"]["Laid"]["levels"][i]["unchanged"] or
                got["sections"]!=before["levels"][i]["sections"]):
                raise ValueError(("LOD",key,i,got,lod))
            counts[key].append(lod["triangles"])
        if counts[key]!=sorted(counts[key],reverse=True):
            raise ValueError("LOD ordering")
        expected=[dict(site=p.site,row=p.row,column=p.i,condition=p.condition(key))
                  for p in cells if p.condition(key)!="set"]
        if want["changed"]!=expected:
            raise ValueError("Stale local changes")
    if len(set(v["sha"] for v in records["states"].values()))!=4:
        raise ValueError("Duplicate roof states")
    for i in range(3):
        if counts["Both"][i]+counts["Laid"][i]!=counts["Slip"][i]+counts["Tear"][i]:
            raise ValueError("Non-additive losses")


def spot(k,cam):
    x,s,a,b=SITES[k]
    def xy(u,v):
        return project(cam,(221+u,370+v*C,.1+CREST-v*S))
    # Allow for the tile overhang, raised neighbours and a one-texel soft shadow.
    pts=np.array([xy(x+dx*(1.54*a+.23),s+ds*(1.54*b+.21)) for dx in (-1,1) for ds in (-1,1)])
    left,top=np.floor(pts.min(axis=0)).astype(int)-2
    right,bottom=np.ceil(pts.max(axis=0)).astype(int)+2
    if left<0 or top<0 or right>=1920 or bottom>=1080:
        raise ValueError("Site partly outside "+k)
    return np.s_[top:bottom,left:right]


def counts(a,b):
    return int((np.max(abs(a-b),axis=2)>22).sum())


def compare(k,cam,images):
    boxes={site:spot(site,cam) for site in SITES}
    answer={}
    for key in ("Slip","Tear","Both"):
        row={}
        for site,region in boxes.items():
            a=images["Laid"][region]
            b=images[key][region]
            changed=counts(a,b)
            diff=counts(b,images[site][region]) if key=="Both" else 0
            if k=="game150":
                # At this scale the clay edges alias. Check the darker exposed
                # backing separately, keeping the raw sensitive counts in the log.
                print("150 m raw",key,site,changed,diff)
                changed=int(((a-b).mean(axis=2)>42).sum())
                if key=="Both":
                    diff=int((abs((b-images[site][region]).mean(axis=2))>42).sum())
            expected=site in CONTENTS[key]
            row[site]=(changed,diff)
            if expected and changed<max(9,a.shape[0]*a.shape[1]*.018):
                raise ValueError(("Missing change",k,key,site,changed))
            if (not expected and changed>max(12,a.shape[0]*a.shape[1]*.013)
                    or diff>max(14,changed*.19)):
                raise ValueError(("Check other site",k,key,site,changed,diff))
        answer[key]=row
    return answer


def check(valid):
    data=checked(full=True)
    evidence(data,read(BUILD/"report.json"))
    from pantile_bundle import members
    dict(members(data,read(WORK/"registry.json")))
    return captures(valid,data,WORK,BASE,TRIAL,HERE/"pantile.ps1",RECIPE,POSES,camera,photo)


def captures(valid,data,work,base,trial,runner,recipe,poses,check_camera,get_frame):
    """Verify the original and four states with exactly the study's signed camera list."""
    if signature(work,"","packages")!=digest(work/"packages.json"):
        raise ValueError("Check import")
    baseline=read(work/"Control/files.json")
    for key in SETS:
        check_run(key,base if key=="Control" else trial,work,runner,
                  mesh=GABLE,additional=(HIP,),poses=poses)
        expected=digest(base/BARN) if key=="Control" else data["states"][key]["sha"]
        log=(work/key/(key+".log")).read_text(encoding="utf-8-sig")
        if (read(work/key/"files.json")!=baseline or signature(work,key,"barn")!=expected
            or signature(work,key,"views")!=digest(recipe)
            or "Map view: building farm_barn (barn_farm, 2 floors, state 0): run-20 model" not in log
            or "Battle tick 1200 hash 74c59d1b4c411375" not in log):
            raise ValueError("Camera, simulation or model drift "+key)
    summary={}
    for k in poses:
        paths={key:get_frame(key,k) for key in SETS}
        cam=read(work/"Control"/(k+".json"))
        for key,p in paths.items():
            valid(p,(1920,1080))
            meta=p.parent/(k+".json")
            if p.stat().st_mtime_ns<meta.stat().st_mtime_ns or (key!="Control" and
                    meta.stat().st_mtime_ns<(work/"packages.json").stat().st_mtime_ns):
                raise ValueError("Stale "+str(p))
            check_camera(k,read(meta),cam)
        images={key:pixels(p) for key,p in paths.items()}
        if k=="shop":
            summary[k]={key:counts(images["Control"],im) for key,im in images.items()}
            if max(summary[k].values())>2200:
                raise ValueError(("Unrelated change",summary[k]))
        elif k=="returning":
            summary[k]={key:float(np.max(abs(pixels(get_frame(key,"roof"))-im),axis=2).mean()) for key,im in images.items()}
            if max(summary[k].values())>6:
                raise ValueError(("Check camera return",summary[k]))
        elif k in AREAS:
            summary[k]=compare(k,cam,images)
        elif k in ("slip","tear","slipSun","tearSun"):
            active=k.removesuffix("Sun").capitalize()
            other="Slip" if active=="Tear" else "Tear"
            delta=counts(images[active],images["Laid"])
            quiet=counts(images[other],images["Laid"])
            combined=counts(images[active],images["Both"])
            if delta<27000 or max(quiet,combined)>.16*delta:
                raise ValueError(("Inspect detail",k,delta,quiet,combined))
            summary[k]=dict(changed=delta,other=quiet,combined=combined)
        else:
            summary[k]=counts(images["Laid"],images["Control"])
        print(k,summary[k])
    return summary


def copies(valid,image):
    from pantile_row import ROW,LOTS,CENTRES,CAMERAS,ventilators,repair_centre,NORTH,SOUTH
    source=read(ROW/"lots.json")
    proofs=read(ROW/"studio.json")
    if (proofs["script"]!=digest(HERE/"pantile_studio.py") or
            proofs["lots"]!=digest(ROW/"lots.json") or
            str((HERE/"pantile_row.py").resolve()) not in source["files"]):
        raise ValueError("Rebuild studio")
    for name,value in source["files"].items():
        if digest(Path(name))!=value:
            raise ValueError("Rebuild "+name)
    expected=[dict(lot=lot,y=y,vents=list(ventilators(lot)),
                   repairs=[list(repair_centre(side,lot)) for side in (NORTH,SOUTH)])
              for lot,y in zip(LOTS,CENTRES,strict=True)]
    if source["rows"]!=expected or source["cameras"]!=json.loads(json.dumps(CAMERAS)):
        raise ValueError("Check examples")
    views={}
    installed={}
    for label,key in [("Together","Row"),("Closer","Pair")]:
        a,b=(ROW/(s+key+".png") for s in ("Address","Repeat"))
        for p in (a,b):
            if digest(p)!=proofs["pics"][p.name] or p.stat().st_mtime_ns<(ROW/"lots.json").stat().st_mtime_ns:
                raise ValueError("Recheck "+p.name)
            valid(p,(1920,1080))
        delta=np.max(abs(pixels(a)-pixels(b)),axis=2)>22
        if key=="Row":
            portions=[np.mean(part) for part in np.hsplit(delta,3)]
            if not portions[0]<.015 or min(portions[1:])<.065:
                raise ValueError(("Check identical farm on left and two changes",portions))
        elif np.mean(delta)<.084:
            raise ValueError("Check vents")
        views[label]=image(a)
        installed[label]=image(b)
    return dict(name="Three barns",source="Blender · roof study",views=views,installed=installed,
                primary="By address",baseline="Identical",
                note="The left barn stays the same. On the other two, compare the timber, clay, earlier repairs and ridge vents. Only the first roof has been tested in Battle.")


def cards(valid,image):
    check(valid)
    return present(valid,image,photo)


def present(valid,image,select,*,lighter=False):
    def card(title,caption,left,right,choices):
        return dict(name=title,note=caption,source="Unreal · private Battle map",primary=left,baseline=right,
            views={label:image(select(state,k)) for label,(k,state,ref) in choices.items()},
            installed={label:image(select(ref,k)) for label,(k,state,ref) in choices.items()})
    look={"Above":"roof","From the yard":"court","Ridge":"ridge","Eaves":"lip","Other slope":"south",
          "Gable":"west","Ground":"yard","Plan":"north","40 m":"game40","90 m":"game90","150 m":"game150",
          "Low sun":"roofSun","Ridge in sun":"ridgeSun","40 m in sun":"game40Sun"}
    damage={"Low patch":("slip","Slip"),"High patch":("tear","Tear"),
            "Low only":("court","Slip"),"High only":("court","Tear"),"Both":("court","Both"),
            "Plan":("north","Both"),"40 m":("game40","Both"),"90 m":("game90","Both"),
            "150 m":("game150","Both"),"Low in sun":("slipSun","Both"),
            "High in sun":("tearSun","Both"),"Both in sun":("courtSun","Both")}
    caption="The same timber barn with overlapping clay tiles. Follow the rolled edges up to the curved ridge. Look for streaks below the joints and the much drier opposite slope."
    primary,baseline="Laid tiles","Original"
    if lighter:
        caption="The lighter roof keeps individual tiles around the broken areas, the ridge and the edges. Compare the long rows between them at 40, 90 and 150 m."
        primary,baseline="Lighter roof","Full detail"
    return (copies(valid,image),card("Barn roof",caption,
                 primary,baseline,{label:(k,"Laid","Control") for label,k in look.items()}),
            card("Roof damage","Compare two separate areas of tile loss, then both together. The battens show through. Each run uses a prebuilt state. Live impacts still need engine work. At 150 m some tile edges shimmer.",
                 "Damaged","Intact",{label:(k,state,"Laid") for label,(k,state) in damage.items()}))
