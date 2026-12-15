"""Gravel fans between the village street and the track masks."""
from math import exp, sin

import numpy as np

from vale_plan import centre

INNER_M = 2.94
LENGTH_M = 5.16
RUT_OFFSET_M = .84
RUT_WIDTH_M = .24
FOOTWAY_END_M = 5.26


def nearest_vertex(metres):
    """Use the same half-even rule for Blender coordinates and JSON anchors."""
    values = np.asarray(metres, dtype=np.float64)
    if not np.all((0 <= values) & (values <= 1024)):
        raise ValueError('Outside Vale terrain')
    return np.rint(values).astype(np.intp)


def crossing(y, side, width, ground):
    """Emit upward facing quads with metre coordinates and per-corner linear tint."""
    previous = None
    for i in range(14):
        t = i/13
        row = []
        for j in range(-10, 11):
            v = j/10
            # Span the dropped kerb on the east. Feather the other ends below
            # the terrain so the ground wear continues through the join.
            a = INNER_M + LENGTH_M*t + t*t*(.105*sin(8*v+y)+.095*sin(5*v))
            paved = side > 0 and a < FOOTWAY_END_M
            flare = max(0, 4.6-a)*.61
            throat = width - max(0, min(1, (a-5.1)/2.4))*(width-1.64)
            ragged = (.095*sin(4*a+y)+.074*sin(y+3*v+2*a)) * (0 if paved else t)
            offset = (throat+flare+ragged)*v + .17*t*sin(y+1.2*a)
            north = y+offset
            east = centre(north)+side*a
            rut = exp(-((abs(offset)-RUT_OFFSET_M-.07*sin(y+a))/RUT_WIDTH_M)**2)
            grain = sin(1.9*y+7*v+3*a)*.07+.065*sin(2.6*y-15*v+7*a)
            lift = .061+.046*min(1, (a-INNER_M)/.65)
            if not paved:
                lift -= (.146*abs(v)**8+.024*rut)*min(1, (a-INNER_M)*1.8)
                lift -= .158*max(0, (a-5.2)/2.6)
            value = (.45+.24*min(1, t*3)+grain)*(1-.44*rut)
            row.append(((east, north, ground(east, north)+lift), (value, .93*value, .78*value)))
        if previous:
            material = 'Setts' if side > 0 and i <= 6 and width < 3 else 'Shoulder'
            for k in range(20):
                quad = [previous[k], row[k], row[k+1], previous[k+1]]
                if side < 0:
                    quad.reverse()
                points, tones = zip(*quad)
                yield points, (material, tones)
        previous = row
