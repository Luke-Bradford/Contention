"""Seat a staged fall on the Vale mesh without changing its origin or horizontal reach."""

from math import atan, cos, sin


def seat(points, grade, x, y, height, scale, reach):
    """+Y world in this study. Test the lower envelope against the relief after each tilt."""
    if scale <= 0 or reach <= 0 or height <= 0:
        raise ValueError("Empty oak")
    pivot = grade(x, y) - .055 + height*scale*.05

    def clearance(a):
        vertical, along = scale*cos(a), scale*sin(a)
        pitch = sin(a)/cos(a)
        return min(pivot - down*vertical + pitch*length - grade(x-side*scale, y-length-down*along)
                   for down, side, length in samples)

    samples = [(a, b, c*reach/height) for a, b, c in points]
    low, high = atan(-.28), atan(.28)
    if not samples or clearance(low) > 0 or clearance(high) < 0:
        raise ValueError("Outside staged slope range")
    for _ in range(13):
        angle = (low + high)*.5
        if clearance(angle) < 0:
            low = angle
        else:
            high = angle
    return pivot, high
