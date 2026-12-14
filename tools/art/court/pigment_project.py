"""One material reading the shared placement floats, plus independent CPU controls."""
import argparse,json,shutil,struct
from pathlib import Path
from variation import seed
from wash_project import WORK as WASH,MASKS,HOUSES,HERE,read,independent,digest,base,verify as wall
from verge_project import copy_files,check_files

WORK=WASH.parent/"Pigment"
SOURCE=WASH/"Full"/"Trial"
MODES=("Live","Static","Swap")
SIZES=("Full","Half","Quarter","Mixed")
CHANNELS={"PaintIndex":"finish/palette","Lightness":"finish/tone","Band":"finish/variant",
          "Dust":"wear/grime","DampLevel":"wear/damp","Chalk":"wear/fade"}
DELTA=set(MASKS)|base.EDIT


def floats(address):
    if not address or "\0" in address:raise ValueError("Stable map and placement required")
    def single(v):return struct.unpack("<f",struct.pack("<f",v))[0]
    return {name:single(seed(address,k)/2**32) for name,k in CHANNELS.items()}


def parameters(mode):
    if mode not in MODES:raise ValueError(mode)
    # The runtime has no material override. The two checks use fixed typed floats.
    if mode=="Live":return dict(zip(CHANNELS,range(len(CHANNELS))))
    keys=HOUSES[::-1] if mode=="Swap" else HOUSES
    return {k:floats("greybox_01/"+actual) for k,actual in zip(HOUSES,keys,strict=True)}


def sources(scale):
    if scale not in SIZES:raise ValueError(scale)
    return {k:(("Full" if layer=="Coat" else "Half") if scale=="Mixed" else scale)
            for k,(_,layer) in MASKS.items()}


def expected(scale):
    return {k:read(WASH/src/"bindings.json")["files"][k] for k,src in sources(scale).items()}


def inputs(scale):
    records=[WASH/src/"bindings.json" for src in sorted(set(sources(scale).values()))]
    return {str(p):digest(p) for p in (*records,HERE/"pigment_import.py",
            HERE/"pigment.ush",HERE/"pigment_project.py",HERE/"variation.py")}


def verify(mode,create=False,stage=None,initial=False,full=False):
    if mode not in MODES:raise ValueError(mode)
    home=WORK/mode
    trial=home/"Trial"
    if create:
        wall("Full")
        copy_files(SOURCE,home,DELTA)
    check_files(SOURCE,home,DELTA,"Content/Bench/Field/Pigment",full)
    if (trial/"Content/Bench/Field/Pigment").exists():raise ValueError("Unexpected packages")
    old=read(home/"copy.json")
    row=independent(home/"scale.json",home)
    files=lambda keys:{k:digest(independent(trial/k,trial)) for k in keys}
    original=lambda keys:{k:old[k][0] for k in keys}
    if files((*base.PATHS,base.MAP))!=original((*base.PATHS,base.MAP)):raise ValueError("Changed shell or map")
    if read(trial/base.MAP)["id"]!="greybox_01":raise ValueError("Wrong placement keys")
    if stage or create:
        if files(DELTA)!=original(DELTA) or row.exists():raise ValueError("Expected a fresh trial")
        if not stage:return
        if stage not in SIZES:raise ValueError(stage)
        for src in sorted(set(sources(stage).values())):
            wall(src)
            if read(WASH/src/"runtime.json")!=read(WASH/"Full/runtime.json"):raise ValueError("Different build")
        for k,src in sources(stage).items():
            if src!="Full":shutil.copyfile(WASH/src/"Trial"/k,independent(trial/k,trial))
        row.write_text(json.dumps(dict(scale=stage,masks=expected(stage)),indent=1))
    spec=read(row)
    scale=spec["scale"]
    if scale not in SIZES or files(MASKS)!=spec["masks"] or spec["masks"]!=expected(scale):
        raise ValueError("Check mask resolution")
    mats=files(base.EDIT)
    if initial or stage:
        if mats!=original(base.EDIT):raise ValueError("Modified source material")
        return
    receipt=read(home/"bindings.json")
    if (receipt!=dict(mode=mode,scale=scale,parameters=parameters(mode),inputs=inputs(scale),files=mats) or
        mats[base.LIME]==old[base.LIME][0] or (mats[base.CORNER]==old[base.CORNER][0])!=(mode=="Live")):
        raise ValueError("Check material sources")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=MODES)
    p.add_argument("--stage",choices=SIZES)
    for k in ("create","initial","full"):p.add_argument("--"+k,action="store_true")
    verify(**vars(p.parse_args()))
