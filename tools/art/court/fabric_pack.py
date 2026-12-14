"""Fit the authored cloth load in millimetres, keeping the shoulder and belt anchors."""
from math import isfinite
from kit_cloth import build,SPINE


def fitted(level,rise_cm):
    if level not in (0,1,2) or not isfinite(rise_cm) or not 0<=rise_cm<=6:
        raise ValueError((level,rise_cm))
    m=build(level)
    # Smooth falloff avoids a kink in the continuous edge tapes. A rim and its
    # stitching get the same lift at the same height regardless of their label.
    for i,((x,y,z),joint) in enumerate(zip(m.points,m.bones)):
        if joint==SPINE and z<1270.:
            t=min(1.,(1270.-z)/202.)
            m.points[i]=(x,y,z+10.*rise_cm*t*t*(3.-2.*t))
    return m
