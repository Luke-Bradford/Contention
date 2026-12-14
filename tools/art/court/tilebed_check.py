"""Check retained tile IDs, geometry, projected damage, lighting and camera returns."""
import re
import numpy as np
from tilebed_project import HERE,WORK,BASE,TRIAL,BUILD,DEPOT,REFERENCE,STATES,BARN,read,digest,checked
from tilebed_motion import POSES,VIEWS,shot,summary
from tilebed_bundle import members
from pantile_check import captures,match,AERIAL,evidence,present
from pantile_uv import charts


def camera(k,cam,other):
    canonical=re.sub("(Drift|Step|Return)$","",k)
    match(canonical,cam,other,{})
    spec=VIEWS[k]
    if len(spec)==3:
        h=int(re.search(r"\d+",canonical).group())
        dx,dy=AERIAL[h]
        spec=(spec[0]+dx,spec[1]+dy,h+.1,cam["pitch_deg"],spec[2],50)
    actual=[*cam["eye_sim_m"],cam["eye_z_m"],cam["pitch_deg"],cam["yaw_deg"],cam["fov_h_deg"]]
    np.testing.assert_allclose(actual,spec,atol=.003,rtol=0)


def geometry(data):
    source=read(BUILD/"report.json")
    evidence(data,source,185714)
    original=read(REFERENCE/"Build/report.json")
    prior=read(REFERENCE/"packages.json")["states"]["Laid"]
    if data["original"]!={k:v for k,v in prior.items() if k!="sha"} or digest(BASE/BARN)!=prior["sha"]:
        raise ValueError("Compare the same intact barn")
    for key in STATES:
        meta=source["states"][key]
        before=original["states"][key]
        if meta["changed"]!=before["changed"]:
            raise ValueError("Changed site or tile ID")
        for i,(row,ref) in enumerate(zip(meta["levels"],before["levels"],strict=True)):
            report=charts(BUILD/f"{key}{i}.glb")
            if (row["unchanged"]!=ref["unchanged"] or row["slots"]!=ref["slots"] or
                    row["triangles"]*4>ref["triangles"] or row["uv"]!=report["ClayTile"] or
                    any(row["uv"]["TEXCOORD_"+u][p] for u in ("0","1") for p in ("half","full"))):
                raise ValueError(("Check clay",key,i))
        if (DEPOT/(key+".uasset")).stat().st_size >= (REFERENCE/"Meshes"/(key+".uasset")).stat().st_size:
            raise ValueError("Review mesh cost")


def check(valid):
    data=checked(full=True)
    geometry(data)
    dict(members(data,read(WORK/"registry.json")))
    captures(valid,data,WORK,BASE,TRIAL,HERE/"tilebed.ps1",HERE/"tilebed_views.json",POSES,camera,shot)
    motion={state:summary(state) for state in ("Control","Laid")}
    for k,before in motion["Control"].items():
        after=motion["Laid"][k]
        if before["samples"]!=after["samples"]:
            raise ValueError("Compare the same region")
        if k in ("game40","game90","game150"):
            if max(before["mean"],after["mean"])>6:
                raise ValueError(("Camera return",k,before,after))
            np.testing.assert_allclose(before["rgb"],after["rgb"],atol=9,rtol=0)
            if not .64<after["contrast"]/before["contrast"]<1.35:
                raise ValueError(("Inspect slope contrast",k,before,after))
        print(k,round(before["mean"],3),round(after["mean"],3),before["over22"],after["over22"])
    return motion


def cards(valid,image):
    check(valid)
    return present(valid,image,shot,lighter=True)
