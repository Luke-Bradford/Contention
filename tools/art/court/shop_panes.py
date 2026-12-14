"""Visual reference for matching a sheet to its opening on the saved grocer."""
from collections import defaultdict
from shop_plan import KEY,WALLS,local
from variation import seed


def relative(point):
    """SW corner metres to Unreal mesh-local centimetres, including the Y reflection."""
    x,y,z=local(point)
    return [round(x*100,3),round(-y*100,3),round(z*100,3)]


def register(openings,faces):
    """Pair the two triangles of each intact sheet and derive stable visual addresses.

    The input contains the UV2 opening number and three SW-relative vertices per
    triangle. Each triangle of a rectangle spans the full width and height.
    """
    groups=defaultdict(list)
    for code,points in faces:
        name=openings[str(code)]
        wall=name.split("/")[0]
        axis=0 if WALLS[wall][0] in "WE" else 1
        coords=[relative(p) for p in points]
        lo,hi=[tuple(f(x) for x in zip(*coords)) for f in (min,max)]
        if lo[axis]!=hi[axis] or hi[1-axis]-lo[1-axis]<10 or hi[2]-lo[2]<5:
            raise ValueError("Expected an upright sheet "+name)
        if len(set(map(tuple,coords)))!=3 or any(
                p[k] not in (lo[k],hi[k]) for p in coords for k in range(3)):
            raise ValueError("Unexpected glazing triangle "+name)
        groups[code,axis,lo,hi].append(set(map(tuple,coords)))
    rows=defaultdict(list)
    for (code,axis,lo,hi),tris in groups.items():
        if len(tris)!=2 or len(tris[0]|tris[1])!=4:
            raise ValueError("Expected two triangles per sheet")
        shared=tris[0]&tris[1]
        if len(shared)!=2 or any(len({p[k] for p in shared})!=2 for k in (1-axis,2)):
            raise ValueError("Triangles must share a diagonal")
        # Number columns in increasing map metres, then panes from sill to head.
        rows[code,axis,lo[1-axis]].append((lo,hi))
    result=[]
    columns=defaultdict(int)
    for (code,axis,horizontal),sheets in sorted(rows.items(),key=lambda r:(
                r[0][0],r[0][2] if r[0][1] else -r[0][2])):
        if len(sheets)!=2:
            raise ValueError("Each column should have a transom")
        column=columns[code]
        columns[code]+=1
        for role,(lo,hi) in zip(("lower","transom"),sorted(sheets,key=lambda v:v[0][2])):
            name=openings[str(code)]
            key=f"{name}/{column}/{role}"
            result.append(dict(opening=code,key=key,seed=seed("greybox_01/"+KEY,key),
                               min_cm=lo,max_cm=hi))
    if set(openings)!={str(i) for i in columns} or len({r["key"] for r in result})!=len(result):
        raise ValueError("Incomplete opening register")
    return result


def find(sheets,opening,local_cm):
    """Offline art review only. A point between sheets selects nothing."""
    hits=[s["key"] for s in sheets if s["opening"]==opening and all(
          (abs(x-a)<=.1 if a==b else a<x<b)
          for x,a,b in zip(local_cm,s["min_cm"],s["max_cm"],strict=True))]
    if len(hits)>1:
        raise ValueError("Ambiguous glazing")
    return hits[0] if hits else None


def check(sheets):
    if len(sheets)!=116:
        raise ValueError("Check the count of sheets")
    for row in sheets:
        centre=[(a+b)*.5 for a,b in zip(row["min_cm"],row["max_cm"])]
        if find(sheets,row["opening"],centre)!=row["key"]:
            raise ValueError("Check "+row["key"])
    key=find(sheets,3,relative((.158,10.85,1.64)))
    if key!="W/10.85/0.54/1/lower":
        raise ValueError("Check the display state")
    return key
