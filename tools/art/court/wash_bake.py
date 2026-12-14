"""Generate linear mip levels of the numeric house masks, keeping the packed channels independent."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image
from wash_project import HERE,HOUSES,MASKS,MODES,BUILD,read,digest,independent,base
from rose_project import BUILD as ROSE
from linden_project import BUILD as LINDEN


def level(a,factor):
    if a.dtype!=np.uint8 or a.ndim!=3 or a.shape[2] not in (3,4):raise ValueError("Packed mask")
    h,w,c=a.shape
    if factor not in (2,4) or h%factor or w%factor:raise ValueError("Whole source blocks required")
    # An opaque or transparent alpha sample stores paint height, never opacity.
    blocks=a.reshape(h//factor,factor,w//factor,factor,c)
    count=factor**2
    return ((blocks.sum(axis=(1,3),dtype=np.uint16)+count//2)//count).astype(np.uint8)


def data(style,site,layer):
    if layer=="Patina":return base.BUILD/style/("T_"+site+".tga")
    if style=="Other":return base.BUILD/style/(site+"_"+layer+".tga")
    return (ROSE if site==HOUSES[0] else LINDEN)/(layer+".png")


def bake(mode):
    style,factor=MODES[mode]
    root=independent(BUILD/mode,BUILD.parent)
    root.mkdir(parents=True,exist_ok=True)
    files=[Path(__file__)]
    masks={}
    for package,(site,layer) in MASKS.items():
        p=data(style,site,layer)
        files.append(p)
        with Image.open(p) as texture:
            original=np.asarray(texture)
        size=4 if layer=="Patina" else 3
        if original.shape!=(2048,4096,size):raise ValueError(p)
        out=root/(Path(package).stem+".tga")
        small=level(original,factor)
        Image.fromarray(small).save(out)
        with Image.open(out) as reopened:np.testing.assert_array_equal(small,np.asarray(reopened))
        drift=np.round(np.abs(original.mean((0,1))-small.mean((0,1))),5)
        if np.max(drift)>.5:raise ValueError("Unexpected channel drift")
        files.append(out)
        masks[package]=dict(source=str(p),file=str(out),size=[small.shape[1],small.shape[0]],
                            channels=size,meanDrift=drift.tolist())
    doc=dict(mode=mode,masks=masks,files={str(p):digest(p) for p in files})
    (root/"masks.json").write_text(json.dumps(doc,indent=1))
    print(mode,len(masks),"packed fields",4096//factor,2048//factor,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("modes",choices=MODES,nargs="+")
    for selected in parser.parse_args().modes:bake(selected)
