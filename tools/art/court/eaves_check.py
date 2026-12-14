"""A separate silhouette study on the same nine lots. Only the building heights change."""
from bank_plots import WORK,STREET,spaced,row
from rose_row import HERE,read,digest

OUT=WORK/"Eaves"
DROP=2.41
OPENINGS={1,2,3,4,33,34,35,36,50,51,55}


def cottage(no,street=STREET):
    return spaced(street,no,"ridge",3)==1


def sources():
    return {str(p):digest(p) for p in (WORK/"scene.json",HERE/"eaves.py",HERE/"eaves_check.py")}


def card(valid,image,pairs):
    from bank_check import CAMERAS
    checks=read(OUT/"checks.json")
    if checks["inputs"]!=sources() or checks["scene"]!=digest(OUT/"Eaves.blend"):
        raise ValueError("Rebuild cottages")
    if checks["short"]!=[x.no for x in row() if cottage(x.no)] or checks["openings"]!=sorted(OPENINGS):
        raise ValueError("Check cottage openings")
    views,control={},{}
    for label in ("All nine","Along the street","At the gate"):
        p=OUT/(CAMERAS[label]+".png")
        base=pairs[label][0]
        photo=read(p.with_suffix(".json"))
        old=read(base.with_suffix(".json"))
        if any(photo[key]!=old[key] for key in ("eye","target","lens","seed","samples")):
            raise ValueError("Camera or rendering mismatch")
        if photo["frame"]!=digest(p) or photo["checks"]!=digest(OUT/"checks.json") or photo["frame"]==old["frame"]:
            raise ValueError("Stale cottage photo")
        valid(p,(1920,1080))
        views[label]=image(p)
        control[label]=image(base)
    return dict(name="Cottages and houses",source="Blender · street study",primary="Mixed heights",
                baseline="Two storeys",views=views,installed=control,
                note="Four addresses have a shorter cottage with a loft. The other five keep their upper floor and rear wing. Compare the roofline, door heights and gaps between buildings. Paint, gardens and camera stay fixed.")
