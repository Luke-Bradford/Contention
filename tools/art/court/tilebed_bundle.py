"""Only the saved, re-opened roof dependencies and four alternatives, in private storage."""
from tilebed_project import (WORK,BASE,TRIAL,BARN,DEPOT,BUILD,REFERENCE,STATES,read,digest,independent)
from pantile_bundle import verified,save
from pantile_kit import SITES,C,S,CREST
from pantile_uv import charts


def members(data,registry):
    weather=REFERENCE/"Build/ClayWear.png"
    textures={"/Game/Bench/Court/Proof/T_Concrete034_"+s for s in ("Color","NormalDX")}
    textures.add("/Game/Bench/Field/Pantile/T_ClayWear_"+digest(weather)[:10])
    for k in ("Fired","Roll"):
        p=independent(BUILD/(k+".png"),BUILD)
        textures.add("/Game/Bench/Field/Tilebed/T_"+k+"_"+digest(p)[:10])
        yield "Source/"+p.name,p
    yield "Source/ClayWear.png",independent(weather,REFERENCE/"Build")
    yield from verified(data,registry,WORK,BASE,TRIAL,BUILD,DEPOT,textures)


def bundle(motion):
    data,reg=(read(WORK/(k+".json")) for k in ("packages","registry"))
    files=dict(members(data,reg))
    source=read(BUILD/"report.json")
    report=dict(use=("Private UE 5.8. Close a matched disposable project, verify seven slot prerequisites, "
                     "copy Content and overlay one state's Content at the same path. No gameplay transitions."),
                original_model=digest(BASE/BARN),graph=reg["graph"],
                required={k:v for k,v in reg["files"].items() if k not in files and k!=BARN},
                coordinates="North slope. Row zero at ridge, column zero at west. Map metres east, north, height.",
                positions={k:[221+x,370+s*C,.1+CREST-s*S] for k,(x,s,a,b) in SITES.items()},
                source_uv_audit={s:[charts(BUILD/f"{s}{lod}.glb") for lod in range(3)] for s in STATES},
                states=source["states"],tiles=source["tiles"],motion=motion,
                sources="Original clay courses and masks on run 20 barn. Local ambientCG CC0 Concrete034.",
                files={k:digest(f) for k,f in files.items()})
    save(WORK,files,report)


if __name__=="__main__":
    from gallery import valid
    from tilebed_check import check
    bundle(check(valid))
