"""Matched lighting, sites and farm terrain in two private Battle runs."""
import re
import numpy as np
from apron_project import HERE,WORK,TRIAL,REFERENCE,BASE,LEVEL,SPARE,GROUND,TYRE,BUILD,DEST,read,digest,verify
from apron_survey import survey,terrain_check
from apron_kit import has_rim
from allotment_check import AERIAL,frame,match,check_run,signature,GABLE,HIP,project,pixels,region

RECIPE=HERE/"apron_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)

def pictures():
    return {k:tuple(frame(k,original,WORK,"Apron",POSES) for original in (False,True)) for k in POSES}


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



def models(data):
    field=read(BUILD/"field.json")
    if any(field[k]!=v for k,v in survey().items()) or not .001<field["damp"]<.02 or field["normal_size"]!=4096:
        raise ValueError("Resurvey tracks")
    for key,name,package,slots in (("ground",GROUND,DEST+"/"+GROUND+".uasset",["Silt","Stubble"]),
                                  ("wheel",TYRE,SPARE,["Tyre","Wheel"])):
        info=data[key]
        mesh=info["mesh"]
        rec=read(BUILD/(name+".json"))
        parent="/Game/"+DEST.removeprefix("Content/")+"/"
        materials=["M_Apron_"+slot+"_"+data["suffix"] for slot in slots]
        if (mesh["nanite"] or info["hulls"] or mesh["slots"]!=slots or rec["slots"]!=slots or
            mesh["triangles"]!=rec["triangles"] or rec["name"]!=name or rec["units"]!="metres"
            or mesh["asset"]!="/Game/"+package[8:-7]+"."+name
            or mesh["materials"]!=[parent+k+"."+k for k in materials]):
            raise ValueError("Check saved mesh "+name)
        if key=="ground":
            if (rec["fit"]["max_error_m"]>.0001 or rec["fit"]["clearance_m"]!=.004 or rec["fit"]["samples"]!=1258
                or info["pivot"]!=[206,384,.1] or info["address"]!=field["address"]):
                raise ValueError("Check yard alignment")
        elif (not .79<rec["size"][0]<.81 or not .038<rec["bounds"][0][2]<.051 or
              not has_rim(220.15,379.9) or has_rim(231.03,394.95)):
            raise ValueError("Check spare tyre placements")


def measure(k,cam,current,control):
    delta=np.max(abs(current-control),axis=2)
    full=int((delta>22).sum())
    if k=="shop":
        return {"full":full}
    if len(VIEWS[k])==3:
        area=delta[region(cam,((208,376),(234,376),(234,398),(208,398)))]
    else:
        area=delta[135:1010,240:1680]
    return dict(full=full,site=int((area>22).sum()))


def validate(k,counts):
    if k=="shop":
        if counts["full"]>2200:
            raise ValueError("Unrelated changes by shop")
        return
    minimum=5000 if "150" in k else 11000 if "90" in k else 15000
    if counts["site"]<minimum:
        raise ValueError(("Check changed pixels",k,counts))


def check_centres(fitted,bare):
    # These two locked close cameras frame the hub around the same pixels.
    # The rusty wheel should contain warm paint, the casing a deep opening.
    a,b=(x[430:500,822:1034,:].astype(np.int16) for x in (fitted,bare))
    if ((a[:,:,0]>a[:,:,1]+14).mean()<.07 or a[:,:,0].mean()<35 or
            (b[:,:,0]<14).mean()<.84 or b[:,:,0].mean()>12):
        raise ValueError("Check per-instance wheel masking")


def check(valid):
    verify(full=True)
    data=read(WORK/"packages.json")
    if signature(WORK,"","packages")!=digest(WORK/"packages.json"):
        raise ValueError("Repeat import")
    models(data)
    for label,project_dir in (("Control",REFERENCE),("Apron",TRIAL)):
        check_run(label,project_dir,WORK,HERE/"apron.ps1",mesh=GABLE,additional=(HIP,),poses=POSES)
        terrain_check(WORK/label,POSES)
        log=(WORK/label/(label+".log")).read_text(encoding="utf-8-sig")
        if ("Battle tick 1200 hash 74c59d1b4c411375" not in log or
            not re.search(r"Map view: dressing 9132 objects: .* tyre 6 ",log)):
            raise ValueError("Check simulation and scatter")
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
            again=max(float(np.max(abs(pixels(a)-pixels(b)),axis=2).mean()) for a,b in zip(pair,paths["barn"]))
            print("Return difference",again)
            if again>6.0:
                raise ValueError("Farm changed on camera return")
    check_centres(pixels(paths["iron"][0]),pixels(paths["casing"][0]))
    return paths



def cards(valid,image):
    pairs=check(valid)
    def pair(name,note,poses):
        return dict(name=name,note=note,source="Unreal · private Battle map",
                    primary="Worked yard",baseline="Original",
                    views={label:image(pairs[key][0]) for label,key in poses.items()},
                    installed={label:image(pairs[key][1]) for label,key in poses.items()})
    return [
        pair("Farmyard","Follow the wheel paths from the gate to the barn. The tractor and covered trailer are present on both sides. The final views use the game camera.",
             {"Yard":"court","Above":"high","Gate":"gate","Yard in sun":"courtSun",
              "Gate in sun":"gateSun","40 m":"game40","90 m":"game90","150 m":"game150",
              "40 m in sun":"game40Sun","90 m in sun":"game90Sun"}),
        pair("Wheel tracks","The tractor’s rear tyres leave a deeper angled print. The trailer has a narrower tread. Look for straw caught against the doors and water in the shallow hollows. These tracks are part of the scenery.",
             {"Wheels":"wheels","Barn":"barn","Doorstep":"sill","Tractor":"bonnet","Trailer":"coupling",
              "Wheels in sun":"wheelsSun","Barn in sun":"barnSun"}),
        pair("Spare wheels","Look either side of the trailer. The same tyre model has a rusty metal centre on the left and an empty casing on the right. Each spare keeps its finish when the camera moves.",
             {"Together":"loading","Fitted":"iron","Bare":"casing","Fitted in sun":"ironSun"})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
