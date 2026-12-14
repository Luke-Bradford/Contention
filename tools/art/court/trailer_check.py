"""Check actual Battle framing and the two map-dependent trailer silhouettes."""
from dataclasses import asdict
import re,json
import numpy as np
from trailer_project import (HERE,WORK,TRIAL,BASE,MAP,DRESSING,BUILD,NAMES,PLOTS,DEST,FILES,GARDENS,placement,
                             digest,read,verify)
from trailer_kit import SHOP,FARM,SLOTS
from allotment_check import AERIAL,frame,match,check_run,signature,GABLE,HIP,project,pixels

RECIPE=HERE/"trailer_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)
FARM_VIEWS={"farm","farmDraw","tandem","rails","farm40","farm90","farm150"}


def pictures():
    return {k:tuple(frame(k,original,WORK,"Trailers",POSES) for original in (False,True)) for k in POSES}


def camera(name,a,b):
    spec=VIEWS[name]
    label=re.sub(r"^(farm|shop)(?=\d)","game",name)
    match(label,a,b,{})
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


def model(idx,record,result,site):
    key=NAMES[idx]
    path="/Game/"+FILES[idx].removeprefix("Content/").removesuffix(".uasset")
    target="/Game/"+DEST.removeprefix("Content/")
    mats=[target+"/M_"+key+"_"+s+".M_"+key+"_"+s for s in SLOTS]
    info=result["mesh"]
    t=(SHOP,FARM)[idx]
    if (record["name"]!=key or record["plot"]!=PLOTS[idx] or site["name"]!=key
        or record["units"]!="metres" or record["front"]!="+X" or record["pivot_m"]!=[0.,0.,0.]
        or record["body"]!=json.loads(json.dumps(asdict(t))) or record["slots"]!=list(SLOTS)
        or info["slots"]!=record["slots"] or info["materials"]!=mats or info["asset"]!=path+"."+key
        or info["triangles"]!=record["triangles"] or result["hulls"] or info["nanite"]):
        raise ValueError("Changed trailer "+key)
    low,high=record["bounds"]
    np.testing.assert_allclose(np.subtract(high,low),record["size"],atol=.0001,rtol=0)
    # Same bounds used by ContentionProps::Fit, plus the actual offsets on each side.
    for i,dimension in enumerate(("length","width")):
        extent=site[dimension]*.5+.3
        if not -extent<=low[i]<0<high[i]<=extent:
            raise ValueError("Outside "+dimension)
    if not -.02<low[2]-t.clearance<.005:
        raise ValueError("Check contact")
    print(site["name"],site["hash"],site["angle"],record["size"],info["triangles"])


def view_box(cam,x,y,length,width):
    points=[project(cam,(x+u,y+v,z)) for u in (-length*.5,length*.5)
            for v in (-width*.5,width*.5) for z in (.1,2.35)]
    lo=np.clip(np.floor(np.min(points,axis=0)),0,cam["output_size"]).astype(int)
    hi=np.clip(np.ceil(np.max(points,axis=0)),0,cam["output_size"]).astype(int)
    if np.any(hi<=lo):
        raise ValueError("Missed trailer")
    return np.s_[lo[1]:hi[1],lo[0]:hi[0]]


def measure(k,cam,current,control):
    delta=np.max(abs(current-control),axis=2)
    full=int((delta>22).sum())
    if k=="door":
        return {"full":full}
    farm=k.removesuffix("Sun") in FARM_VIEWS
    x,y=(227,387) if farm else (554,497)
    if len(VIEWS[k])==3:
        box=view_box(cam,x,y,6.4 if farm else 4.5,2.5)
        area=delta[box]
    else:
        box=np.s_[135:945,240:1680]
        area=delta[box]
    im=current[box]
    red,green,blue=im[:,:,0],im[:,:,1],im[:,:,2]
    # Warm ochre planks and cooler worn enamel on the opposite trailer.
    colour=(red>green+17)&(green>blue+7) if farm else (green>red+9)&(blue>red+4)
    return dict(full=full,site=int((area>22).sum()),paint=int((colour&(area>22)).sum()))


def validate(k,counts):
    if k=="door":
        if counts["full"]>2200:
            raise ValueError("Check unaffected shop door")
        return
    minimum=90 if "150" in k else 240 if "90" in k else 1100 if "40" in k else 5400
    if counts["site"]<minimum:
        raise ValueError(("Missing trailer",k,counts))
    if k in ("shop","farm","draw","farmDraw") and counts["paint"]<3000:
        raise ValueError(("Check paint",k,counts))


def contacts(values):
    if set(values)!=set(PLOTS):
        raise ValueError("Missing trailer")
    for ident,t in zip(PLOTS,(SHOP,FARM)):
        expected={f"axle{i}_{s}" for i in range(len(t.axles)) for s in (-1,1)}|{"leg"}
        if (set(values[ident])!=expected or
            any(not (-31 if k=="leg" else -20)<d<6 for k,d in values[ident].items())):
            raise ValueError("Check wheel or stand on "+ident)


def check(valid):
    verify(full=True)
    heights=read(WORK/"contact.json")
    if (heights["script"]!=digest(HERE/"trailer_contact.py")
        or heights["geometry"]!=digest(BUILD/"checked.json")
        or heights["ground"]!=digest(GARDENS/"Build"/"checked.json")):
        raise ValueError("Recheck ground contact")
    contacts(heights["contact_mm"])
    data=read(WORK/"packages.json")
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json")
        or data["sites"]!=placement(read(BASE/MAP),read(BASE/DRESSING))):
        raise ValueError("Resurvey the trailer sites")
    for i,name in enumerate(NAMES):
        model(i,read(BUILD/(name+".json")),data["models"][name],data["sites"][PLOTS[i]])
    for label,project_dir in (("Control",BASE),("Trailers",TRIAL)):
        check_run(label,project_dir,WORK,HERE/"trailers.ps1",mesh=GABLE,additional=(HIP,),poses=POSES)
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
            again=max(float(np.max(abs(pixels(a)-pixels(b)),axis=2).mean()) for a,b in zip(pair,paths["shop"]))
            print("Return difference",again)
            if again>6.0:
                raise ValueError("Shop changed on camera return")
    return paths


def cards(valid,image):
    pairs=check(valid)
    def pair(name,note,poses):
        return dict(name=name,note=note,source="Unreal · private Battle map",
                    primary="New models",baseline="Original",
                    views={label:image(pairs[key][0]) for label,key in poses.items()},
                    installed={label:image(pairs[key][1]) for label,key in poses.items()})
    return [
        pair("Yard trailers",
             "The shop has a short trailer with produce crates. The farm has a longer covered trailer. Compare each with the green trailer originally used in both yards. The map chooses both models in the same Battle run.",
             {"Shop":"shop","Farm":"farm","Shop front":"draw","Farm front":"farmDraw",
              "Shop in sun":"shopSun","Farm in sun":"farmSun","Across the yard":"trailer"}),
        pair("Wheels and cargo",
             "Look at the mudguard and the replacement plank by the shop. At the farm, follow the ropes over the canvas and check the wheels against the ground. The loads are fixed in place.",
             {"Shop wheel":"tyre","Crates":"crate","Side boards":"loose","Farm wheels":"tandem",
              "Cover":"rails","Shop wheel in sun":"tyreSun","Cover in sun":"railsSun"}),
        pair("Trailers at height",
             "The shop trailer sits on gravel. The farm trailer stands across from the tractor. Check how far the open bed and covered load stay distinct as the camera rises.",
             {"Shop · 40 m":"shop40","Farm · 40 m":"farm40","Shop · 90 m":"shop90","Farm · 90 m":"farm90",
              "Shop · 150 m":"shop150","Farm · 150 m":"farm150","Shop in sun":"shop40Sun","Farm in sun":"farm40Sun"})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
