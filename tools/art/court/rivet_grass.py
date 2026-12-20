"""Press nearby stems with the falling Lift skirt, in hull-relative world centimetres."""

from math import hypot


def sweep(frames):
    # Sample across both skins and along the rubber lip of spur_sheet.sheet(1).
    # Include flight between rendered frames and the final rocking motion.
    for step, row in frames.items():
        yield step, [tuple(row[i]+x*row[i+3]+y*row[i+6]+z*row[i+9] for i in range(3))
                     for x in (-43., -22., 0., 22., 43.)
                     for y, z in ((1., -17.), (-5., 0.), (6., 0.), (-5., 16.),
                                  (8., 16.), (-5., 32.), (2., 32.))]


def loading(path, root, radius, height):
    """Return a sparse curve of peak compression. The stroke survives the bounce."""
    if min(radius, height) <= 0.:
        return {}
    x, y, z = root
    reach = 12.+min(51., .68*radius)
    result = {}
    force = 0.
    for step, points in path:
        for a, b, c in points:
            if not -12. < c-z < height or abs(x-a) >= reach or abs(y-b) >= reach:
                continue
            side = max(0., hypot(x-a, y-b)-12.) / (reach-12.)
            vertical = max(0., c-z) / height
            level = min(1., 1.22*(1.-vertical)) * max(0., 1.-side*side)
            if level > force + .015:
                force = level
                result[step] = level
    return result
