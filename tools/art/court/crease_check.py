"""Projection of the bent steel onto the two side views of the unlit check."""
from math import radians, sin, cos, tan


def camera(h):
    if h not in (40, 150):
        raise ValueError(h)
    return radians(42.17779 if h == 40 else 52.78174)


def screen(quad, h, sign, wreck):
    # Wreck kit is mounted with -90 yaw. The panel pin is at (80,0,103) cm.
    pitch = camera(h)
    focal = 960./tan(radians(25.))
    depth = (h-1.)*100./sin(pitch)
    outline = []
    for x, y, z in quad:
        if wreck:
            x, y = y, -x
        x += 80.
        z += 3.
        k = focal/(depth-sign*y*cos(pitch)-z*sin(pitch))
        outline.append((sign*x*k, (sign*y*sin(pitch)-z*cos(pitch))*k))
    return outline


def outside(x, y, quad, pad):
    # Distance beyond any edge, independent of winding. Allow the coarse
    # mesh's wider rolled rim and the footprint of one pixel.
    edges = list(zip(quad, quad[1:]+quad[:1]))
    cross = []
    for (a, b), (c, d) in edges:
        dx, dy = c-a, d-b
        cross.append(((y-b)*dx-(x-a)*dy)/(dx*dx+dy*dy)**.5)
    return min(cross) < -pad and max(cross) > pad
