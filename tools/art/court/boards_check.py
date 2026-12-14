"""Measure just the finish against the same camera on the worked yard."""
import numpy as np
from boards_project import HERE,WORK,TRIAL,BASE,APRON,read,digest,verify
from apron_check import camera,frame,check_run,signature,GABLE,HIP,pixels,pictures
from apron_check import VIEWS as EARLIER,POSES as ALL

RECIPE=HERE/"boards_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)


def check(valid):
    verify(full=True)
    if any(EARLIER[k]!=pose for k,pose in VIEWS.items()):
        raise ValueError("Check reference viewpoints")
    check_run("Apron",BASE,APRON,HERE/"apron.ps1",mesh=GABLE,additional=(HIP,),poses=ALL)
    check_run("Boards",TRIAL,WORK,HERE/"boards.ps1",mesh=GABLE,additional=(HIP,),poses=ALL)
    if (signature(WORK,"","packages")!=digest(WORK/"packages.json") or
            signature(WORK,"Boards","views")!=digest(HERE/"apron_views.json") or
            read(WORK/"Boards/files.json")!=read(APRON/"Apron/files.json")):
        raise ValueError("Reference or trial drift")
    pairs={}
    ref=pictures()
    for k in POSES:
        f=frame(k,False,WORK,"Boards",ALL)
        g=ref[k][0]
        metas=[p.parent/(k+".json") for p in (f,g)]
        camera(k,*map(read,metas))
        for p,m in zip((f,g),metas):
            valid(p,(1920,1080))
            if m.stat().st_mtime_ns>p.stat().st_mtime_ns:
                raise ValueError("Old image "+k)
        if metas[0].stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns:
            raise ValueError("Old run "+k)
        diff=np.max(abs(pixels(f)-pixels(g)),axis=2)
        count=int((diff>22).sum())
        print(k,count)
        if k=="shop":
            if count>2200:
                raise ValueError("Changed another building")
        elif k=="game150":
            if count<250:
                raise ValueError("Check barn at 150 m")
        elif k=="returning":
            if np.max(abs(pixels(f)-pixels(pairs["barn"][0])),axis=2).mean()>6:
                raise ValueError("Finish changed on return")
        elif count<(1200 if k.startswith("game") else 2400):
            raise ValueError("Inspect timber "+k)
        elif k=="barn" and (diff[:395]>22).sum()<90000:
            raise ValueError("Inspect cladding and doors")
        pairs[k]=(f,g)
    return pairs


def cards(valid,image):
    pairs=check(valid)
    angles={"Doors":"barn","Threshold":"sill","Gate":"gate","Yard":"court","Doors in sun":"barnSun",
            "Yard in sun":"courtSun","40 m":"game40","90 m":"game90","40 m in sun":"game40Sun"}
    return [dict(name="Barn timber",source="Unreal · private Battle map",
        note="Follow the boards along the wall and across the doors. The same barn has a different grain and finish on each board. The ground, windows, roof and brickwork stay in place.",
        primary="By board",baseline="Original",
        views={k:image(pairs[v][0]) for k,v in angles.items()},
        installed={k:image(pairs[v][1]) for k,v in angles.items()})]


if __name__=="__main__":
    from gallery import valid
    check(valid)
