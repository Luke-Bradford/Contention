"""Per-building art controls for the Vale exteriors. Coordinates are local metres."""
from random import Random

import numpy as np


def profile(name):
    rng = Random('vale/'+name)
    return dict(sag_m=round(rng.uniform(.077, .181), 4),
                run=round(rng.uniform(.24, .76), 4),
                gap_m=round(rng.uniform(.28, .88), 4) if rng.random() < .49 else 0,
                wash=round(rng.uniform(.58, .93), 4), phase=round(rng.uniform(0, 6.28), 4))


def spanning_roof(has_tiles, materials):
    return has_tiles or any(name.partition('.')[0] in ('Sheet', 'ProfileSheet') for name in materials)


def deflection(co, record):
    """Continuous movement across shared surfaces, zero at ground floor and below."""
    lower, upper = np.array(record['bounds_m'])
    span = np.maximum(upper-lower, .01)
    x, y, z = co.T
    axis = record['axis']
    u = np.clip((co[:, axis]-lower[axis])/span[axis], 0, 1)
    influence = np.clip(((z-lower[2])/span[2]-.42)/.31, 0, 1)
    droop = np.sin(np.pi*u)**2
    ripple = np.sin(.93*x+.23*y+record['phase'])*np.cos(.55*y)
    return -record['sag_m']*influence*(droop+.17*ripple)


def fit(name, co, tile):
    """Find the top range and a continuous eave on each exposed side."""
    if len(co) == 0 or not np.isfinite(co).all() or not np.isfinite(tile).all():
        raise ValueError(name)
    low, high = co.min(axis=0), co.max(axis=0)
    axis = int(np.argmax((high-low)[:2]))
    record = dict(profile(name), bounds_m=[low.tolist(), high.tolist()], axis=axis, gutters=[], caps=[])
    if not len(tile):
        return record
    roof = tile[tile[:, 2] > low[2]+.54*(high[2]-low[2])]
    if len(roof) < 6:
        return record
    crest = roof[roof[:, 2] > roof[:, 2].max()-.18]
    axis = record['axis'] = int(np.argmax(np.ptp(crest[:, :2], axis=0)))
    lateral = 1-axis
    length = np.ptp(crest[:, axis])
    if length > 4 and np.ptp(crest[:, lateral]) < .68:
        # A run of overlapping ridge caps with small misalignments and lifted ends.
        rng = Random(name+'/ridge')
        intervals = np.linspace(crest[:, axis].min(), crest[:, axis].max(), int(length/.38)+1)
        for a, b in zip(intervals, intervals[1:]):
            points = np.zeros((2, 3))
            points[:, axis] = (a, b+.016)
            points[:, lateral] = np.median(crest[:, lateral])+rng.uniform(-.016, .016)
            points[:, 2] = crest[:, 2].max()+rng.uniform(-.043, -.016)
            points[:, 2] += deflection(points, record)
            points[1, 2] += rng.uniform(.012, .05)
            record['caps'].append(np.round(points, 4).tolist())
    for sign in (-1, 1):
        side = sign*np.max(roof[:, lateral]*sign)
        edge = roof[abs(roof[:, lateral]-side)<.085]
        if len(edge)<4 or np.ptp(edge[:, axis])<4 or np.ptp(edge[:, 2])>.39:
            continue
        start, end = edge[:, axis].min()+.1, edge[:, axis].max()-.1
        centre = start+(end-start)*record['run']
        width = record['gap_m'] if sign == 1 else 0
        sections = [(start, centre-width/2), (centre+width/2, end)] if width else [(start, end)]
        for i, (a, b) in enumerate(sections):
            count = int(np.ceil((b-a)/.42))+1
            points = np.empty((count, 3))
            points[:, axis] = np.linspace(a, b, count)
            points[:, lateral] = side+.035*sign
            points[:, 2] = np.median(edge[:, 2])-.079
            points[:, 2] += deflection(points, record)
            if width and i == 0:
                points[-1, 2] -= .26
                points[-1, lateral] += .09
            record['gutters'].append(np.round(points, 4).tolist())
    return record
