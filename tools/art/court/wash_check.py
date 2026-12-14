"""Evaluate the two reduced scales against the same finish and the original camera repeat."""
import argparse,json,re
import numpy as np
from patina_check import POSES,frames,photo,match,BAD,registration
from wash_project import WORK,CONTROLS
from wash_project import MASKS,MODES,source,verify,digest,read

# Local rectangles are in original 1920 x 1080 pixels, clipped to the wall.
DETAIL={"brick":("whole_detail",slice(225,898),slice(372,1344)),
        "sill":("whole_sills",slice(379,601),slice(292,634)),
        "lower":("whole_porch",slice(663,807),slice(515,804)),
        "mark":("whole_street",slice(661,706),slice(852,950))}
SCRIPT="wash.ps1"


def inspect(mode,full):
    verify(mode,full=full)
    home=WORK/mode
    if MODES[mode][1]==1:return
    log=(home/"Import.log").read_text(encoding="utf-8-sig")
    if "Verified six smaller wall masks" not in log or re.search(BAD,log):
        raise ValueError("Review mask import "+mode)



def compare(a,b,mask=None):
    # Count a changed pixel once, regardless of how many channels moved.
    diff=np.abs(a.astype(np.int16)-b.astype(np.int16))
    if mask is not None:diff=diff[mask]
    if not diff.size:raise ValueError("Empty wall sample")
    peak=diff.max(axis=-1)
    return dict(pixels=peak.size,mean=round(float(np.mean(diff)),4),
                p95=int(np.percentile(peak,95,method="higher")),
                over8=int((peak>8).sum()),over22=int((peak>22).sum()))


def details(key,a,b):
    results={}
    for label,(pose,y,x) in DETAIL.items():
        if key!=pose:continue
        aa,bb=a[y,x],b[y,x]
        mean=lambda q:q.astype(np.float64).mean(axis=2)
        # Quantify contrast across individual cracks and the edge of the missing coat.
        def edge(q):
            c=mean(q)
            return float(np.mean(np.abs(c[:-1,1:]-c[:-1,:-1]))+
                         np.mean(np.abs(c[1:,:-1]-c[:-1,:-1])))
        if edge(aa)<.01:raise ValueError(label)
        h=compare(aa,bb)
        h["edgeRatio"]=round(edge(bb)/edge(aa),4)
        results[label]=h
    return results


def size(mode):
    result={}
    for k in MASKS:
        before=(source(mode)/k).stat().st_size
        after=(WORK/mode/"Trial"/k).stat().st_size
        if not 0<after<before:raise ValueError(("Check mask size",mode,k))
        result[k]=[before,after]
    return result


def group(mode,valid):
    src=MODES[mode][0]
    data=frames(mode,valid,WORK/"Stills",WORK,SCRIPT)
    control=CONTROLS[src]
    inspect(control,False)
    original=frames(control,valid,WORK/"Stills",WORK,SCRIPT)
    same=lambda name:{k:v[0] for k,v in read(WORK/name/"copy.json").items()}
    if same(mode)!=same(control):raise ValueError("Different control")
    for k in POSES:
        match(k.split("_")[1],data[k][1],original[k][1],targets={})
    return original,data


def evaluate(mode,original,data):
    # Select the region from the difference between the two full-size finishes.
    # The smaller masks never decide which pixels are measured.
    opposite="Other" if MODES[mode][0]=="Current" else "Current"
    alternate=CONTROLS[opposite]
    report=dict(sizes=size(mode),all={},walls={},details={},mark={})
    for i,k in enumerate(POSES,1):
        a,b=photo(original[k]),photo(data[k])
        report["all"][k]=compare(a,b)
        report["details"].update(details(k,a,b))
        if k!="whole_shop":
            path=WORK/"Stills"/alternate/f"{alternate}_{i:02}_{k}.png"
            selection=np.abs(a-photo((path,None))).max(axis=2)>22
            if selection.sum()<300:raise ValueError("Check painted area "+k)
            report["walls"][k]=compare(a,b,selection)
        if k=="whole_street":patch=b[661:706,852:950].copy()
        if k in ("light_street","open_street","reset_street"):
            report["mark"][k]=registration(b[661:706,852:950],patch)
    if report["all"]["whole_shop"]["over22"]>200:raise ValueError("Check unchanged shop")
    if any(a>=4. or b<=2*a for a,b in report["mark"].values()):raise ValueError("Lost wall registration")
    return report


def check(mode,valid,save=False,full=False):
    inspect(mode,full)
    original,data=group(mode,valid)
    alternate=CONTROLS["Other" if MODES[mode][0]=="Current" else "Current"]
    inspect(alternate,False)
    other=frames(alternate,valid,WORK/"Stills",WORK,SCRIPT)
    record=dict(bindings=digest(WORK/mode/"bindings.json"),
                controls={name:digest(WORK/name/"bindings.json") for name in CONTROLS.values()},
                original={k:digest(v[0]) for k,v in original.items()},
                alternate={k:digest(v[0]) for k,v in other.items()},
                images={k:digest(v[0]) for k,v in data.items()})
    file=WORK/mode/"quality.json"
    if save:
        q=evaluate(mode,original,data)
        for key in ("whole_game40","whole_game90","whole_game150","whole_corner","whole_street","open_corner"):
            print(mode,key,q["walls"][key])
        print(mode,q["details"],"Sizes",np.sum(list(q["sizes"].values()),axis=0))
        file.write_text(json.dumps(dict(record=record,measurements=q),indent=1))
    elif read(file)["record"]!=record:raise ValueError("Review texture changes")
    return data


if __name__=="__main__":
    from gallery import valid
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=[m for m,v in MODES.items() if v[1]>1])
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    check(a.mode,valid,True,a.full)
