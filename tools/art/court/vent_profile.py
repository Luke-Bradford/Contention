"""Analytic, constant-velocity fixture for the private GPU and public C++ checks."""
from math import atan2, cos, expm1, hypot, sin


def curve(point, normal, speed, wind, age, *, end=3.):
    """The point is the hole's position in cm at the instant of the hit."""
    young, old = max(0., age-end), min(1.5, age)
    if not 0. <= young < old or not 0. < end <= 60.:
        raise ValueError('No visible interval')
    slip = [v-w for v, w in zip(speed, wind)]
    yaw = atan2(slip[1], slip[0]) if hypot(*slip[:2]) > 100. else 0.
    c, s = cos(yaw), sin(yaw)
    path = []
    for i in range(6):
        t = young+(old-young)*i/5
        lag = t+expm1(-3.4*t)/3.4
        pulse = -expm1(-5*t)
        x, y, z = [p+v*age-lag*d+63*pulse*n for p, v, d, n in zip(point, speed, slip, normal)]
        path.append((c*x+s*y, c*y-s*x, z+142*t+31*pulse))

    rows = list(zip(*path))
    x, y, z = [(min(a)+max(a))*.5 for a in rows]
    centre = (c*x-s*y, s*x+c*y, z)
    size = [(max(a)-min(a)+46.+110.*old)*1.001 for a in rows]
    return centre, yaw, size, rows, young, old


def profile(point, normal, speed, wind, age, *, end=3., sky=.8, seed=7):
    centre, yaw, size, rows, young, old = curve(point, normal, speed, wind, age, end=end)
    data = []
    for k in (0, 2, 4):
        for a, width in zip(rows, size):
            lo = (max(a)+min(a)-width)*.5
            lower, upper = [int((p-lo)/width*2047+.5) for p in a[k:k+2]]
            data.append(lower+2048*upper)
    phase = ((seed*2654435761 & 0xffffffff) >> 8)*(16./16777216.)
    data.extend([*(v*.01 for v in size), young, old, phase+age, min(1., end*10.), sky])
    return centre, yaw, data
