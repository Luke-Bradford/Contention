"""Clock for the observed inbound flight, hit, ground contacts and sound."""

from math import hypot

YAW = 108
FPS = 30
FRAMES = 120
HZ = 120  # Plate solver steps per second.
SIM_HZ = 20
ARRIVAL = (1216 - 1200) * HZ // SIM_HZ  # Elapsed solver steps from launch.


def tick(index):
    """Return the 120 Hz step relative to the impact for one video frame."""
    if index not in range(FRAMES):
        raise ValueError("Outside shot")
    return index * (HZ // FPS) - ARRIVAL


def streak(start, end, step):
    """Return a straight guide to the entry at the observed speed, in world cm."""
    if not -ARRIVAL <= step < 0:
        return
    dx, dy, dz = (b-a for a, b in zip(start, end, strict=True))
    length = hypot(dx, dy, dz)
    flat = hypot(dx, dy)
    if not 100 < flat <= length < 40000:
        raise ValueError("Invalid approach")
    x = (dx/length, dy/length, dz/length)
    y = (-dy/flat, dx/flat, 0.)
    z = (-x[2]*y[1], x[2]*y[0], flat/length)
    nose = length*(1.+step/ARRIVAL)
    # Taper the hot core behind the nose. Never project beyond the hit.
    for back, span, width, scale in ((0., 114., 24., 13.), (50., 254., 18., 5.), (211., 338., 12., 1.4)):
        visible = min(nose-back, span)
        if visible > 0:
            centre = [p+v*(nose-back-.5*visible) for p, v in zip(start, x)]
            yield centre, (x, y, z), (.01*visible, .01*width, .01*width), (scale, .69*scale, .28*scale, .75)


def contacts(frames):
    """Coalesce closely spaced support impulses before placing one-shot sounds."""
    last = -12
    for step, row in sorted(frames.items()):
        impulse = row[36]
        if step-last >= 12 and impulse > 75:
            yield step, impulse, row[37]
            last = step
