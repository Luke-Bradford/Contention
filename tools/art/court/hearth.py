"""Reference for #1073. Consume the fire clock and alight slots from the sim presentation."""
from math import floor, isfinite

RECESS_M = .035
CLOCK_EPSILON_S = .001


def bounds(opening):
    """Centre, dimensions of a 100 cm cube before applying the kit transform. UE local metres."""
    x, z = opening['xz_m']
    w, h = opening['span_m']
    if not all(map(isfinite, (x, z, w, h))) or min(w, h) <= 0:
        raise ValueError('Invalid opening')
    depth = min(.68, h*.49)
    return (x, -RECESS_M-.5*depth, z), (1.536*w, depth, 1.536*h/1.12)


def check_pair(openings, focus_cm):
    """The straight-on GPU test splits the image through the gap between both fire volumes."""
    if len(openings) != 2:
        raise ValueError('Need two openings')
    (left, a), (right, b) = map(bounds, openings)
    if not left[0]+a[0]*.5 < focus_cm/100 < right[0]-b[0]*.5:
        raise ValueError('Test focus does not separate the two ordered openings')


def sample(index, phase):
    flux = index['flux']
    if not flux or not isfinite(phase):
        raise ValueError('Missing flux or invalid phase')
    p = (phase % 1)*len(flux)
    i = floor(p)
    return flux[i % len(flux)]*(1-(p-i))+flux[(i+1) % len(flux)]*(p-i)


def payload(index, age, stage, sources):
    """Use ignition age, never component age. Keep the original slot order, with None for gaps."""
    if type(stage) is not int or stage not in range(5):
        raise ValueError('Invalid fire stage')
    if stage in (0, 4):
        # Reset may already have released the old ignition clock and opening table.
        return [0.]*10, []
    if not isfinite(age) or age < 0 or len(sources) > 5:
        raise ValueError('Invalid window group')
    coats = [0.]*5
    lights = [0.]*5
    fire = []
    for i, source in enumerate(sources):
        if source is None:
            continue
        offset, level, elapsed = source
        if not isfinite(offset) or not 0 <= level <= 1 or not isfinite(elapsed) or elapsed < 0:
            raise ValueError('Invalid flame')
        # Two timestamps derived from the simulation may round differently on reload.
        if elapsed > age + CLOCK_EPSILON_S:
            raise ValueError('Window predates ignition. Restore the original fire clock on rebuild')
        elapsed = min(elapsed, age)
        phase = (offset + age*(index['fps']/len(index['flux']))) % 1
        if stage in (1, 2):
            # Smoke starts at every opening. Flames deepen the mark over that opening only.
            # Retain the deposit even when light is culled. A newly lit opening starts pale.
            amount = .18*min(1., age/16.)+.82*min(1., elapsed/12.)
            coats[i] = amount*(.86+.14*(offset % 1))
            lights[i] = level*sample(index, phase)
        if level > 0:
            fire.append((i, (phase, level, float(offset % 1 >= .5))))
    return coats+lights, fire


def panel(width, height, side, above):
    """Use measured free side and head space. Centre relative to the original sill midpoint."""
    if not all(map(isfinite, (width, height, side, above))) or min(width, height) <= 0 or min(side, above) < 0:
        raise ValueError('Invalid panel')
    w = width+2*min(side, .6)
    h = height+min(above, 2.2)
    d = min(.68, height*.49)
    return (0., .024-.5*d, .5*h), (w, d, h), (width/w, height/h)


def templates(index, pieces):
    """Regular single-bay marks. Avoid the clipped and unusually large breach openings."""
    for key, first in sorted(index['first'].items()):
        for i, hole in enumerate(pieces[key]['openings']):
            w, h = hole['span_m']
            x = hole['xz_m'][0]
            top = hole['lintel_m']
            if .98 <= w <= 1.06 and 1.1 <= h <= 1.2 and 1. <= x <= 3.15 and top < 6.:
                yield (first+i, x, top)
