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


def blocked(quad, h, sign, wreck, u, v, vertices, indices):
    """Test the line from a mark centre to the probe camera on this panel alone."""
    if not indices or len(indices) % 3:
        raise ValueError('Missing panel triangles')
    eye = (-80., sign*100.*(h-1.)/tan(camera(h)), 100.*h-103.)
    if wreck:
        eye = (-eye[1], eye[0], eye[2])
    point = [a+min(u, v)*(c-a)+max(0., u-v)*(b-a)+max(0., v-u)*(d-a)
             for a, b, c, d in zip(*quad)]

    def sub(a, b):
        return tuple(x-y for x, y in zip(a, b))

    def cross(a, b):
        x, y, z = a
        i, j, k = b
        return y*k-z*j, z*i-x*k, x*j-y*i

    def dot(a, b):
        return sum(x*y for x, y in zip(a, b))

    # Double-sided segment against mesh LOD 0. Ignore the steel itself
    # within 1 mm of the intended mark.
    ray = sub(eye, point)
    epsilon = .1/dot(ray, ray)**.5
    for i in range(0, len(indices), 3):
        a, b, c = (vertices[indices[j]] for j in range(i, i+3))
        ab, ac = sub(b, a), sub(c, a)
        normal = cross(ray, ac)
        det = dot(ab, normal)
        if abs(det) < 1.e-8:
            continue
        offset = sub(point, a)
        x = dot(offset, normal)/det
        if 0. <= x <= 1.:
            n = cross(offset, ab)
            y = dot(ray, n)/det
            if 0. <= y <= 1.-x and epsilon < dot(ac, n)/det < 1.:
                return True
    return False
