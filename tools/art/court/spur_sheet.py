"""Alternate Ardent steel side sheets. Driving axes in metres, +Y outboard."""

from math import cos, sin

from brew_fittings import IRON, PAINT, RIM, RUBBER, WEB, Metal, mul

NAMES = ("Deep", "Lift", "Fold")
# From the rear on each bank. Forward seats get longer returns.
BANK = (1, 2, 0, 1, 2, 0, 0, 2, 1, 1, 0, 2, 1, 0)


def sheet(kind):
    """Both skins, pin bosses, folded toe and clipped rubber use the same pivot."""
    m = Metal()
    enamel = (PAINT, (.139, .139, .079), (.173, .147, .099))[kind]
    # A broad bevel catches the sky along the upper quarter. The foot
    # turns back towards the track. The hinge line stays at the carrier.
    def steel(sec):
        x = (sec - 4) * .115
        end = (x / .46) ** 8
        camber = (.022, -.014, .018)[kind] * sin(5.3 * x + kind)
        flank = .083 + camber - .019 * end
        toe = -.071 + .026 * end + (.014, -.036, .042)[kind] * x
        return [
            (x, -.061, .323 - .021 * end), (x, .023, .336 - .027 * end),
            (x, flank, .231), (x, flank - .019, toe + .053),
            (x, .022, toe), (x, -.053, toe),
        ]

    def join(section, steps, shades):
        # The end profile winds clockwise seen along +X from the outside.
        a = section(0)
        m.face(a, shades[-1])
        for j in range(1, steps + 1):
            b = section(j)
            for k, tint in enumerate(shades):
                m.face([a[k-1], b[k-1], b[k], a[k]], tint)
            a = b
        m.face(a[::-1], shades[-1])

    join(steel, 8, (IRON, mul(enamel, 1.23), enamel, mul(enamel, .83), WEB, IRON))
    # Hemmed splash guard. Vary the cut and curl as geometry so that a
    # round passing underneath misses and the same edge can dig into soil.
    def apron(sec):
        u = (sec - 6.) / 6.
        x = u * .441
        wave = sin(5.4 * u + kind) + .34 * cos(11. * u + .5)
        clip = (.042, .062, .096)[kind] * abs(u) ** 5
        torn = .051 * max(0., 1. - abs(sec-9)) if kind == 2 else 0.
        bottom = (-.302, -.198, -.254)[kind] + clip + torn + .01*wave + (.01, .028, -.05)[kind]*u
        curl = .034 + (.025, -.016, .046)[kind]*u + .012*wave
        return [(x, -.032, -.039), (x, .012, -.039), (x, .022, -.096),
                (x, curl+.012, bottom+.017), (x, curl, bottom), (x, -.008, -.103)]

    m.hem = [point for j in range(13) for point in apron(j)[3:5]]
    join(apron, 12, (RUBBER, IRON, IRON, mul(RUBBER, 1.45), WEB, RUBBER))
    for side in (-1, 1):
        x = .307 * side
        # Mount and pivot match History::mounted and the two carrier stays.
        m.box((x, -.018, .341), (.119, .091, .066), IRON)
        m.tube((x-.051, -.018, .372), (x+.051, -.018, .372), .028, RIM, 8)
        m.tube((x, .036, .185), (x, .11, .185), .027, IRON, 7)
        m.tube((x, .107, .185), (x, .123, .185), .016, RIM, 6)
    # Narrow return at the exposed seam. Spurs are kept clear of the
    # next panel's envelope even during a hinge swing.
    m.box((.438, .02, .135), (.045, .131, .331), WEB, edge=.013)
    return m
