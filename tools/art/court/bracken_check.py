"""Match roster, vegetation counts, exposure and actual location in the private trial."""
import re,json
import numpy as np
import crossing_check as c
import bracken_blade as blades
from bracken_project import ROOT,HERE,WORK,TRIAL,SOURCE,MODELS,REPORT,verify,read,digest,road

PLAN=HERE/"bracken_views.json"
VIEWS=read(PLAN)
REVIEW=ROOT/"review.json"
COVER="699800 clumps: bracken_dead 14183 field_fallow 5530 grass_rough 660166 grass_verge 14751 log_fallen 315 molehill 1457 reeds_low 2241 sedge_tussock 775 stump 382"


def validate(d,mode,name,sky,script):
    work={"Tar":road.WORK,"Wood":WORK,"Edge":blades.WORK}[mode]
    for key,path in dict(script=HERE/script,plan=PLAN,sky=HERE/"daylight.json",inputs=work/"bindings.json",
                         runtime=work/"Trial/Binaries/Win64/UnrealEditor-Contention.dll").items():
        if c.signature(d.parent,name,key)!=digest(path):raise ValueError(("Stale",mode,name,key))
    log=(d/(name+".log")).read_text(encoding="utf-8-sig")
    c.playback(log,sky)
    if re.findall(r"Map view: ground cover ([^\r\n]+)",log)!=[COVER,COVER]:
        raise ValueError("Vegetation placement count changed")
    return log


def camera(k,info,sky,ref):
    if k in c.VIEWS:
        if VIEWS[k]!=c.VIEWS[k]:raise ValueError(k)
        return c.camera(k,info,sky,ref)
    _,height,pose=VIEWS[k]
    if height or not info["frozen"] or info["height_above_ground_m"]<.55:raise ValueError(k)
    for name,v in dict(output_size=[1920,1080],scalability_level=2,screen_percentage=100,
            dynamic_resolution_mode=0,light_preset="lowsun" if sky=="Sun" else "overcast").items():
        if info[name]!=v:raise ValueError((k,name))
    ev=12.2 if sky=="Sun" else 11.86
    values=[*info["eye_sim_m"],info["eye_z_m"],info["pitch_deg"],info["yaw_deg"],info["fov_h_deg"],
            info["roll_deg"],info["ev100"]]
    np.testing.assert_allclose(values,[*map(float,pose.split()),0,ev],rtol=0,atol=.004)
    if ref is not None and info!=ref:raise ValueError(("Changed camera",k))


def series(mode,sky,ref=None):
    d=ROOT/"Views"/mode/sky
    log=validate(d,mode,sky,sky,"bracken_edge.ps1" if mode=="Edge" else "bracken.ps1")
    stamps=re.findall(r"-ContentionAt [\d.]+ s: Shot \(capture after (\d+) frames",log)
    if (list(map(int,stamps))!=[round(t*30)-1 for t,_,_ in VIEWS.values()]
        or re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",log)!=list(VIEWS)
        or log.count("taken with size: 1920 x 1080")!=len(VIEWS)):raise ValueError("Frame order")
    result={}
    for i,k in enumerate(VIEWS,1):
        p=d/f"{sky}_{i:02}_{k}.png"
        raw=d/(k+".json")
        if not (d/"plan.sha256").stat().st_mtime_ns<raw.stat().st_mtime_ns<=p.stat().st_mtime_ns:
            raise ValueError("Stale frame "+k)
        c.valid(p,(1920,1080))
        info=read(raw)
        camera(k,info,sky,ref[k][1] if ref else None)
        result[k]=(p,info)
    return result


def luma(a):
    return a[:,:,0]*.2126+a[:,:,1]*.7152+a[:,:,2]*.0722


def sample(a):
    if not a.size:raise ValueError("Empty crop")
    y=luma(a)
    lo,mid,hi=np.percentile(y,[10,50,90])
    return dict(median=round(float(mid),2),spread=round(float(hi-lo),2),
                pale=round(float(np.mean(y>218)),4),range=[round(float(v),2) for v in (lo,hi)])


def measurements(original,final):
    values={}
    for k in VIEWS:
        a,b=[c.photo(group[k]) for group in (original,final)]
        values[k]=c.compare(a,b)
        if k in ("south","heel"):
            grass=np.s_[285:367,50:329] if k=="south" else np.s_[521:579,23:238]
            for name,region in dict(grass=grass,sky=np.s_[0:55,901:1015],
                                    asphalt=np.s_[768:934,581:798]).items():
                values[k][name]=[sample(z[region]) for z in (a,b)]
        if k=="path":
            values[k]["trees"]=c.compare(a[220:402,1050:1910],b[220:402,1050:1910])
    return values


def sources(full=False):
    verify(full=full)
    blades.verify(full=full)
    c.check_log(blades.WORK/"Import.log","Verified the dry blade material")
    c.check_log(WORK/"Import.log","Verified the two bracken meshes and southern verge")
    groups={}
    for sky in ("Cloud","Sun"):
        groups["Tar",sky]=series("Tar",sky)
        groups["Wood",sky]=series("Wood",sky,groups["Tar",sky])
    groups["Wood","Tint"]=series("Wood","Tint",groups["Wood","Cloud"])
    for sky in ("Cloud","Sun","Tint"):
        groups["Edge",sky]=series("Edge",sky,groups["Wood",sky])
    return groups


def record(groups):
    runs={}
    for (mode,sky),frames in groups.items():
        d=ROOT/"Views"/mode/sky
        runs[mode+sky]=dict(log=digest(d/(sky+".log")),
            frames={k:[digest(p),digest(d/(k+".json"))] for k,(p,_) in frames.items()})
    return dict(assets=digest(REPORT),blade=digest(blades.REPORT),processor=digest(HERE/"bracken_check.py"),runs=runs)


def review():
    groups=sources()
    if read(REVIEW)["source"]!=record(groups):raise ValueError("Stale woodland review")
    return groups


def ensure(stats):
    for sky,m in stats.items():
        if m["control"]["over22"]>900:raise ValueError(("Off site changed",sky))
        if min(m[k]["over22"] for k in ("roots","fronds","bank","shade","canopy"))<40000:
            raise ValueError(("No visible bracken change",sky))
        if m["path"]["trees"]["over22"]<1000:raise ValueError("Inspect trees behind EDP")
        for k in ("south","heel"):
            for region in ("sky","asphalt"):
                a,b=m[k][region]
                if abs(a["median"]-b["median"])>1.5:raise ValueError(("Inspect reference",k,region))
            if sky=="Sun":
                a,b=m[k]["grass"]
                if a["pale"]<.75 or b["pale"]>.06 or b["spread"]<=a["spread"]+4:
                    raise ValueError(("Check southern glare",k,a,b))


def capture():
    groups=sources(full=True)
    stats={sky:measurements(groups["Tar",sky],groups["Edge",sky]) for sky in ("Cloud","Sun")}
    for sky,rows in stats.items():
        print(sky,{k:v["over22"] for k,v in rows.items()},"trees",rows["path"]["trees"]["over22"])
    ensure(stats)
    # Measure how much of the bright grass was left after the ground alone.
    partial=measurements(groups["Tar","Sun"],groups["Wood","Sun"])
    print("South",partial["south"]["grass"],"final",stats["Sun"]["south"]["grass"][1])
    teams={k:c.team_sample(k,c.photo(groups["Edge","Cloud"][k]),c.photo(groups["Edge","Tint"][k])) for k in c.FOCUS}
    print(teams)
    REVIEW.write_text(json.dumps(dict(source=record(groups),stats=stats,groundOnly=partial,overlay=teams),indent=1))


if __name__=="__main__":capture()
