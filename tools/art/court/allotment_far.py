"""Keep the surveyed ground and all planted sites. Reuse the exact leaf tips and centres."""
from collections import Counter
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from allotment_form import build


def reduced(rec):
    m=build(rec)
    # The first two sections are terrain triangles. Keep the full terrain
    # so paths, boundary alpha, furrow shadows and plant roots cannot move.
    n=m.tags["ridges"]+m.tags["apron"]
    faces=m.faces
    m.faces=faces[:n]
    if any(len(f[0])!=3 for f in m.faces):
        raise ValueError("Changed terrain grids")
    m.tags=Counter(ridges=m.tags["ridges"],apron=m.tags["apron"])
    # After scattering, the house ends with canes and the shop starts
    # each plant with a six-sided stalk. Omit all tiny loose surface detail.
    start=next(i for i,f in enumerate(faces[n:],n)
               if m.slots[f[1]]=="Oak" or (m.greens and len(f[0])==6))
    at=start
    while at<len(faces):
        ids,slot,col,*_=faces[at]
        if m.slots[slot]!="Savoy":
            if m.slots[slot] not in ("Oak","SillTint"):
                raise ValueError("Unexpected scatter after plants")
            m.section("stems")
            m.face(ids,m.slots[slot],col)
            at+=1
            continue
        # Each quad strip has four quads across. Fan leaves have seven
        # segments along the blade, cupped and inner leaves have six.
        root=ids[0]
        rows=7 if root+35 in m.charts and m.charts[root+35][1]>.95 else 6
        if (m.charts[root][1]>.015 or m.charts[root+rows*5+4][1]<.98
            or faces[at+4*rows-1][0][2]!=root+rows*5+4):
            raise ValueError("Leaf chart has changed")
        m.section("leaves")
        for a,b in ((0,rows//2),(rows//2,rows)):
            for j in (0,2):
                u,v=root+5*a+j,root+5*b+j
                m.face((u,u+2,v+2,v),"Savoy",col)
        at+=4*rows
    used=sorted({v for f in m.faces for v in f[0]})
    ind={v:i for i,v in enumerate(used)}
    m.points=[m.points[v] for v in used]
    m.paint={ind[v]:p for v,p in m.paint.items() if v in ind}
    m.charts={ind[v]:uv for v,uv in m.charts.items() if v in ind}
    m.faces=[(tuple(ind[v] for v in inds),*etc) for inds,*etc in m.faces]
    return m


def main():
    from allotment_far_project import CLOSE,BUILD,NAMES,read,digest
    from allotment_survey import survey
    import allotment_export as exporter
    # Use the original FBX exporter, colours, UV rounding and readback in
    # a separate background Blender process, with a different model source.
    exporter.BUILD=exporter.art.OUT=BUILD
    exporter.garden=reduced
    BUILD.mkdir(exist_ok=True,parents=True)
    inputs=[Path(__file__).resolve(),CLOSE/"checked.json"]
    for source,expected in read(CLOSE/"checked.json").items():
        if digest(Path(source))!=expected:
            raise ValueError("Rebuild the close meshes first")
    for rec,name in zip(survey(),NAMES,strict=True):
        inputs+=exporter.export(rec,name)
        original=read(CLOSE/(name+".json"))
        reduced_record=read(BUILD/(name+".json"))
        for key in ("slots","sites","plot","gate","address","pivot_m"):
            if original[key]!=reduced_record[key]:
                raise ValueError("Distance change in "+key)
    (BUILD/"checked.json").write_text(json.dumps({str(f):digest(f) for f in inputs},indent=1))


if __name__=="__main__":
    main()
