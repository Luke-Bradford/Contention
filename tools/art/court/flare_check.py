"""Linear red readback on an unlit roof. Measure spread independently of exposure."""
from math import isfinite
from statistics import median


def footprint(red):
    # The effective number of contributing pixels is unchanged by uniform gain.
    total = sum(red)
    if not isfinite(total) or total <= 0 or min(red) < 0:
        raise ValueError('Invalid or blank fire')
    return total*total/sum(v*v for v in red)


def expansion(before, after):
    if len(before) != len(after):
        raise ValueError('Changed fire target size')
    ratio = footprint(after)/footprint(before)
    peak_ratio = max(after)/max(before)
    if ratio <= 1.5 or peak_ratio > 3.:
        raise ValueError(f'Check flame coverage ({ratio}) or relative peak ({peak_ratio})')
    return ratio


def motion(red):
    """Mean absolute changes normalised to both frames, including the loop seam."""
    if len(red) != 64 or len({len(frame) for frame in red}) != 1:
        raise ValueError('Expected 64 equally sized frames')
    for frame in red:
        footprint(frame)
    delta = [sum(abs(x-y) for x, y in zip(a, b))/(sum(a)+sum(b)) for a, b in zip(red[-1:]+red[:-1], red)]
    if min(delta) <= 0 or max(delta) > 2.5*median(delta):
        raise ValueError('Frozen frame or discontinuity')
    return median(delta), delta[0], max(delta)


def smoke_ratio(before, after, developed):
    if len(before) != len(after) or not before:
        raise ValueError('Missing smoke sample')
    a, b = sum(before), sum(after)
    if not isfinite(a+b) or min(a, b) <= 0 or min(before) < 0 or min(after) < 0:
        raise ValueError('Invalid or blank smoke')
    peak = max(abs(x-y) for x, y in zip(before, after))
    if developed:
        if not .1 < b/a < .85:
            raise ValueError('Check daylight soot response')
    elif peak != 0:
        raise ValueError(f'Changed cold smoke or glow by {peak}')
    return b/a, peak
