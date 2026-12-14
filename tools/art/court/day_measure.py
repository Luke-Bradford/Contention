"""Read real grey-card buffers and unchanged screen patches at the tram street."""
import sys
import numpy as np
from PIL import Image
from day_project import WORK,HERE

sys.path.insert(0,str(HERE.parents[1]/"unreal"))
from meter_cards import card_mask,luminance
from exr_read import read_exr


def metering(pre,base):
    mask=card_mask(base)
    lum=luminance(pre)
    h,w=mask.shape
    if lum.shape!=mask.shape:
        raise ValueError("Keep screen percentage at 100")
    # Both cards must be square, centred opposite one another and clear of any
    # nearly-grey objects. Sample only their interiors to avoid filtered edges.
    measurements=[]
    for side in (-1,1):
        x0=round(w*(.5+side*.264))
        y0=round(h*.53)
        y,x=np.nonzero(mask[y0-100:y0+100,x0-100:x0+100])
        if len(x)<100:
            raise ValueError("Missing card")
        x=x+x0-100
        y=y+y0-100
        cx,cy=int(np.median(x)),int(np.median(y))
        cut=np.s_[cy-22:cy+22,cx-22:cx+22]
        if np.mean(mask[cut])<.97 or not np.isfinite(lum[cut]).all():
            raise ValueError("Card occluded")
        values=np.array([np.median(pre[c][cut]) for c in "RGB"])
        if np.min(values)<=0:
            raise ValueError("Unlit card")
        measurements.append((float(np.median(lum[cut])),float(values[2]/values[0]),cx,cy))
    a,b=measurements
    return dict(open=a,shade=b,ratio=a[0]/b[0])


def cards(folder,key):
    return metering(*(read_exr(folder/(key+"_"+k+".exr")) for k in ("pre","base")))


def luma(path,box):
    with Image.open(path) as im:
        arr=np.asarray(im.crop(box))[:,:,:3]
        return np.percentile(arr@[.2126,.7152,.0722],[10,50,90])


def measure(row,shop):
    return dict(sky=luma(row,(550,46,1306,165)),display=luma(shop,(928,728,1631,902)),
                upstairs=luma(shop,(900,186,1430,479)))


if __name__=="__main__":
    for mode in sys.argv[1:]:
        folder=WORK/mode
        for f in sorted(folder.glob("*_pre.exr")):
            print(mode,f.name,cards(folder,f.name[:-8]))
        for row in sorted(folder.glob("*_row.png")):
            key=row.name.split("_")[-2]
            shop=next(folder.glob("*_"+key+"_shop.png"))
            print(mode,key,{k:v.round(1) for k,v in measure(row,shop).items()})
