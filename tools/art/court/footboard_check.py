"""Check private Battle cab imports, same-pose stills and drives."""
import json,re,sys
import numpy as np
from footboard_project import WORK,MODES,PARKED,BASES,HERE,PLAN,read,digest,verify,seat,MAP,MATS,ASSET,CAB
from gallery import valid
import enamel_check as fleet
import driver_check as driver
from driver_check import (signature,BAD,capture,camera,pairs,LIGHT,SUN,VIEWS,rgb,delta,region,movie)
from fleet_check import same_camera
from nose_check import parked_frames
from rim_check import SCENARIO,VIEWS as SHOTS

SCRIPT="footboard.ps1"


def frames(mode,valid):
    static=WORK/"Stills"
    root=static/mode
    text=capture(static,mode,SCRIPT,["overcast",LIGHT,SUN],work=WORK)
    if (signature(static,mode,"views")!=digest(HERE/"driver_views.json")
        or text.count("taken with size: 1920 x 1080")!=len(VIEWS)
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",text)!=list(VIEWS)
        or "Orders: move squads" in text):
        raise ValueError("Check stills "+mode)
    shots={}
    for i,key in enumerate(VIEWS,1):
        path=root/f"{mode}_{i:02}_{key}.png"
        meta=root/(key+".json")
        if not (WORK/mode/"model.json").stat().st_mtime_ns<meta.stat().st_mtime_ns<=path.stat().st_mtime_ns:
            raise ValueError("Stale "+key)
        valid(path,(1920,1080))
        data=read(meta)
        label="sun" if key.endswith("Sun") else key
        camera(label,data,{label:VIEWS[key]})
        shots[key]=(path,data)
    return shots



ROW=read(HERE/"footboard_views.json")


def rows(mode):
    if mode in PARKED:
        return parked_frames(WORK,mode,valid,"footboard_row.ps1","footboard_views.json",ROW,SCENARIO)
    return parked_frames(WORK,mode,valid,SCRIPT,"rim_views.json",SHOTS,SCENARIO)


BUFFER_BAD=BAD+r"|nearly zero (?:tangents|normals)"
REBUILT=re.compile(r"(?m)^\[[\d.:-]+\]\[\s*\d+\]LogStaticMesh: Display: SM_adc_ltv_Hull has some nearly zero "
                    r"(tangents|bi-normals) which can create some issues\. \(Tolerance of 1E-4\)$")


def reload_mesh(home,asset):
    fresh=read(home/"normals.json")
    info=(home/"Buffers.log").read_text(encoding="utf-8-sig")
    if (fresh["model"]!=digest(home/"Trial"/asset) or fresh["imported"]!=digest(home/"model.json") or
        fresh["script"]!=digest(HERE/"footboard_normals.py") or "Verified render buffer inventory" not in info
        or re.search(BUFFER_BAD,info)):
        raise ValueError("Inspect reloaded mesh "+home.name)
    levels=fresh["levels"]
    if len(levels)!=3 or any(len(row)!=3 for row in levels):raise ValueError("Missing section")
    return levels


def check_levels(fresh,stock,drawn,expected=None):
    for i,(row,original,level) in enumerate(zip(fresh,stock,drawn,strict=True)):
        if sum(p["triangles"] for p in row)!=level["tris"]:raise ValueError("Lost triangles")
        for j,(p,q) in enumerate(zip(row,original,strict=True)):
            if (p["short"] or not .8<p["shortest"]<1.2 or p["bad"]>q["bad"]
                 or not 0<=p["maxDot"]<=max(.02,q["maxDot"])):
                raise ValueError(("Tangent regression",i,j))
            if expected:
                before=expected[i][j]
                if (before["vertices"]!=p["vertices"] or before["tris"]!=p["triangles"]
                    or before["short"]!=p["short"] or before["count"]!=p["bad"]
                    or abs(before["worst"]-p["maxDot"])>1.e-5):
                    raise ValueError("Buffers changed on disk")


def repair(home,report,log):
    proof=home/"basis.json"
    if report.get("basis")!=digest(proof) or report["prior"]==report["files"][ASSET]:
        raise ValueError("Missing revised cab")
    record=read(proof)
    text=(home/"Basis.log").read_text(encoding="utf-8-sig")
    if (record["script"]!=digest(HERE/"footboard_basis.py") or "Verified rebuilt cab tangents" not in text
        or re.search(r": Error:|LogMaterial: Warning|Failed to compile Material",text)):
        raise ValueError("Review cab rebuild")
    check_levels(reload_mesh(home,ASSET),reload_mesh(WORK/"Plain",ASSET),report["drawn"]["lods"],
                 record["trials"][-1]["detail"])
    # Only resolve paired diagnostics from the initial import once the replacement
    # has survived a new editor process and each rendered section matches.
    if REBUILT.findall(log)!=["tangents","bi-normals"]*3:
        raise ValueError("Unexpected initial import diagnostics")
    return REBUILT.sub("",log)


def audit(mode,full):
    verify(mode,full=full)
    if mode in BASES:return
    home=WORK/mode
    check=WORK/("Tyre" if mode in PARKED else mode)
    log=(check/"Import.log").read_text(encoding="utf-8-sig")
    report=read(home/"model.json")
    if mode in seat.CREW:log=repair(home,report,log)
    if re.search(BUFFER_BAD,log) or "Verified cab step and door paint" not in log:raise ValueError("Import issue "+mode)
    key="Park" if mode in PARKED else seat.CREW[mode]
    if report["key"]!=key:raise ValueError("Cab type")
    model=report["drawn"]
    if len(model["lods"])!=3 or len(model["slots"])!=3:raise ValueError("Lost section")
    for row,level in zip(read(PLAN)["models"][key],model["lods"],strict=True):
        if (row["triangles"]!=row["original"]-row["removed"]+row["added"]
            or level!=dict(tris=row["triangles"],sections=3,uv=5,mapping=[0,1,2])):
            raise ValueError("Check running boards")
    if mode in PARKED:
        from footboard_print import stamp
        check_levels(reload_mesh(WORK/"Tyre",CAB),reload_mesh(WORK/"Plain",ASSET),model["lods"])
        log=(WORK/"Tyre/Press.log").read_text(encoding="utf-8-sig")
        if (re.search(BAD,log) or "Verified open stencil on parked cab" not in log or
            report.get("press")!=stamp() or report.get("unprinted")==report["files"].get(fleet.PAINT)):
            raise ValueError("Review markings")
    if mode in PARKED and report["files"]!=read(WORK/"Tyre/model.json")["files"]:
        raise ValueError("Mismatched parked models")

def pair_data(x,y,keys):
    counts={}
    for key in keys:
        pairs(x[key][1],y[key][1])
        a=delta(x[key],y[key])
        counts[key]=int((a>22).sum())
        if key.startswith("game") and key in VIEWS:
            outside=counts[key]-int((a[380:650,825:1140]>22).sum())
            if outside>64:raise ValueError("Check terrain around cab")
    return counts


def zones(old,new):
    a=rgb(old["doors"][0])
    b=rgb(new["doors"][0])
    if a.shape!=b.shape or a.shape!=(1080,1920,3):raise ValueError("Door camera")
    change=np.abs(a-b).max(2)>22
    def area(l,t,r,h):return int(change[t:h,l:r].sum())
    result=dict(panel=area(1100,390,1194,490),rail=area(978,577,1520,646),
        grass=area(967,719,1440,961),wheel=area(640,675,907,848))
    print("Door check",result,flush=True)
    if result["panel"]<500 or result["rail"]<3000 or result["grass"]>300 or result["wheel"]>500:
        raise ValueError("Inspect step, wheels and below the cab")
    return result


def assignment():
    from footboard_marks import trial
    trial()
    base=read(WORK/"Tyre/copy.json")
    def changed(a,b):return {k for k in set(a)|set(b) if a.get(k,[None])[0]!=b.get(k,[None])[0]}
    if changed(base,read(WORK/"Shop/copy.json")):raise ValueError("Shop baseline")
    if changed(base,read(WORK/"Identical/copy.json"))!={MAP}:raise ValueError("Parking")
    if changed(base,read(WORK/"Ochre/copy.json"))!={MAP,*[k for k in MATS if not k.endswith("_22.uasset")]}:
        raise ValueError("Check paint control")
    start=read(WORK/"Current/copy.json")
    if changed(start,read(WORK/"Plain/copy.json")):raise ValueError("Field baseline")
    if not changed(start,read(WORK/"Other/copy.json"))<=seat.FILES:raise ValueError("Driver inputs")


def preflight(mode):
    audit(mode,True)
    (WORK/mode/"check.json").write_text(json.dumps(receipt(mode),indent=1))
    print("Verified full copy",mode,flush=True)


def receipt(mode):
    root=WORK/mode
    return {str(p):digest(p) for p in (root/"model.json",root/"copy.json",root/"runtime.json",
                                     HERE/"footboard_project.py",HERE/"verge_project.py")}


def report(full=False):
    for mode in MODES:
        log=WORK/mode/"check.json"
        if full and (not log.exists() or read(log)!=receipt(mode)):preflight(mode)
        if read(log)!=receipt(mode):raise ValueError("Check full copy "+mode)
        audit(mode,False)
    assignment()
    shop={k:rows(k) for k in (*PARKED,"Shop")}
    field={k:frames(k,valid) for k in (*seat.CREW,"Plain")}
    for key in SHOTS:
        if not all(same_camera(shop["Tyre"][key][1],r[key][1]) for r in shop.values()):
            raise ValueError("Different parking camera")
    for key in ROW:
        if not same_camera(shop["Ochre"][key][1],shop["Identical"][key][1]):
            raise ValueError("Check close-ups")
    # The earlier Rim control has the original wheel. Shop has the same wheel
    # as Tyre and isolates the new cab work on the #862 executable.
    previous=parked_frames(fleet.WORK,"Control",valid,fleet.SCRIPT,"rim_views.json",SHOTS,SCENARIO)
    variation=fleet.observed(*(shop[k] for k in PARKED),previous)
    different={k:int((delta(shop["Tyre"][k],shop["Shop"][k])>22).sum())
               for k in ("quarter","side","group","groupSun","game40","game90","game150")}
    print("Parked intervention",different,flush=True)
    if min(different["quarter"],different["side"])<2000:raise ValueError("Review step")
    cab=pair_data(field["Plain"],field["Current"],VIEWS)
    checks=zones(field["Plain"],field["Current"])
    people=driver.evaluate(field["Current"],field["Other"],list(seat.CREW))
    extra=doors(shop)
    table={**shop,**field}
    results=dict(stills={k:{n:[digest(p),meta] for n,(p,meta) in g.items()} for k,g in table.items()},
                 models={k:digest(WORK/k/"model.json") for k in table},cabs=cab,checks=checks,
                 variation=variation,shop=different,people=people,doors=extra)
    return table,results


def review(full=False):
    table,results=report(full)
    file=WORK/"stills.json"
    if full:file.write_text(json.dumps(results,indent=1))
    if read(file)!=json.loads(json.dumps(results)):raise ValueError("Review matching cabs")
    return table


def footage():
    audit("Current",False)
    result=dict(cab=digest(WORK/"Current/model.json"),config=digest(movie.CONFIG),
                processor=digest(HERE/"drive_motion.py"),takes={})
    for view in movie.LABELS:
        take=movie.check(view,WORK,SCRIPT)
        print(view,take["changed"],take["repeatPixels"],flush=True)
        result["takes"][view]=dict(source=take,movie=movie.encode(view,WORK))
    (WORK/"motion.json").write_text(json.dumps(result,indent=1))


def glyph(a):
    if a.shape!=(1080,1920,3):raise ValueError("Check stencil camera")
    red,green,blue=a[355:532,719:899].astype(np.int16).transpose(2,0,1)
    mask=(red>148)&(blue-red<14)
    if not .11<mask.mean()<.36:raise ValueError("Lost the white figure")
    return mask


def open_three(mask):
    # The two gaps on the left must be clear and the stroke opposite them complete.
    if mask.shape!=(177,180):raise ValueError("Wrong scale")
    for band in (slice(60,72),slice(105,117)):
        if mask[band,23:41].mean()>.16 or mask[band,69:80].mean()<.6:
            raise ValueError("Closed figure on No. 30")


def distance(a,b):
    return round(1.-float(np.sum(a&b))/float(np.sum(a|b)),4)


def doors(shop):
    stats={}
    masks={}
    for label in ("","Sun"):
        entries=[]
        for i in range(3):
            key="door"+str(i)+label
            old,new=[rgb(shop[m][key][0]) for m in ("Identical","Ochre")]
            x,y=glyph(old),glyph(new)
            if i==2:open_three(y)
            masks[key]=y
            change=np.abs(old-new).max(2)>22
            coat=change[336:596,936:1471]
            board=change[803:941,248:1690]
            entries.append(dict(ink=distance(x,y),coat=int(coat.sum()),step=int(board.sum())))
        print("Door variations",label,entries,flush=True)
        if (entries[1]["ink"]>.13 or min(entries[i]["ink"] for i in (0,2))<.19 or
            max(entries[1][k] for k in ("coat","step"))>90 or
            min(entries[i]["coat"] for i in (0,2))<300):
            raise ValueError("Check the fixed cab")
        stats[label or "Cloud"]=entries
    match=[distance(masks["door"+str(i)],masks["door"+str(i)+"Sun"]) for i in range(3)]
    print("Change in glyph across skies",match,flush=True)
    if max(match)>.19:raise ValueError("Check the printed numbers")
    return dict(appearance=stats,skies=match)


if __name__=="__main__":
    if sys.argv[1:]==["--motion"]:footage()
    elif len(sys.argv)==1:review(True)
    else:raise SystemExit("No arguments for stills or --motion")
