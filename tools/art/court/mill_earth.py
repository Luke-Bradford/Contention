"""Fine grade, worn paths and cultivated ground for the 150 m Mill Lane study."""
import numpy as np
from mill_site import LO, HI, envelope, smooth, lane, road, elevations

# Drive centre lines follow the gate locations, then turn into working yards.
# Quadratic Bezier control points are survey metres, final value is track width.
ACCESS = (
    ((510, 437), (489, 435), (463, 441), 3.7),
    ((471, 439), (470, 442), (468, 451), 3.5),
    ((509, 471), (483, 470), (461, 476), 3.1),
    ((518, 481), (547, 477), (553, 489), 3.8),
    ((515, 521), (541, 517), (552, 534), 3.4),
    ((501, 560), (464, 558), (458, 574), 3.7),
    ((511, 565), (533, 569), (583, 582), 4.3),
)
WALKS = (
    ((499, 442), (499.4, 438.2), (498.1, 436.4), 1.37),
    ((503, 449), (506, 448), (512, 448), 1.37),
    ((485, 478), (484, 474), (482, 471), 1.21),
    ((489, 482), (498, 481), (511, 481), 1.25),
    ((494, 482), (498, 485), (496, 489), .86),
    ((492, 488), (488, 484), (486, 484), .83),
    ((525, 494.8), (520, 494.8), (518, 494.6), 1.6),
    ((518, 503), (520, 501), (521, 499), 1.3),
    ((528, 535), (527, 530), (526, 521), 1.1),
    ((535, 536), (547, 535), (554, 537), 1.4),
    ((529, 455), (525, 456), (518, 456), 1.2),
    ((488, 577), (495, 574), (502, 574), 1.1),
    ((477, 524), (466, 523), (449, 525), .96),
    ((469, 525), (463, 534), (463, 548), .87),
    ((487, 526), (499, 521), (501, 511), .78),
)
# Fixed foundations and the ends of the fitted paving.
PADS = (
    (485, 440, 503, 455), (461, 449, 475, 459), (478, 476, 492, 487),
    (460, 480, 466, 488), (459, 526, 491, 540), (470, 569, 494, 585),
    (449, 575, 464, 585), (524, 450, 547, 462), (525, 487, 545, 504),
    (548, 491, 564, 503), (517, 502, 521, 507), (519, 527, 542, 545),
    (545, 529, 563, 545), (494, 488, 498, 494),
)
# Worked strips of kitchen garden, permanent pasture and mown church grass.
# Each strip has its own headland direction and cultivation width.
BEDS = (
    (442, 445, 456, 461, -.11, .76), (439, 472, 456, 493, .08, .94),
    (533, 475, 544, 480, -.09, .64), (557, 477, 576, 487, -.075, .83),
    (548, 505, 570, 511, .08, .81), (554, 557, 577, 570, .12, .74),
    (442, 563, 457, 574, -.1, .94), (519, 465, 533, 469, .12, .73),
)


def noise(x, y, length, seed):
    """Smooth nonperiodic value field. Fixed lattice for identical samples on any grid."""
    if not np.isfinite(length) or length <= 0:
        raise ValueError('Invalid lattice spacing')
    for axis in (x, y):
        if not np.isfinite(axis).all() or np.any(axis < LO) or np.any(axis > HI):
            raise ValueError('Noise samples outside the Mill Lane patch')
    # Bounds include the rotated patch plus one cell for interpolation.
    rng = np.random.default_rng(seed)
    n = int(np.ceil(1.5*(HI-LO)/length))+3
    values = rng.uniform(-1, 1, (n, n)).astype('f')
    x, y = (x-LO)/length, (y-LO)/length
    a, b = .916*x+.4*y, .916*y+.4*((HI-LO)/length-x)
    i, j = np.asarray(a, dtype='i'), np.asarray(b, dtype='i')
    u, v = (a-i).astype('f'), (b-j).astype('f')
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    return ((values[j, i]*(1-u)+values[j, i+1]*u)*(1-v)
            +(values[j+1, i]*(1-u)+values[j+1, i+1]*u)*v)


def rectangle(x, y, x0, y0, x1, y1):
    return np.maximum(np.maximum(x0-x, x-x1), np.maximum(y0-y, y-y1))


def distance(x, y, points):
    """Distance to a short smooth route, including rounded ends."""
    a, b, c = np.asarray(points, 'f')
    best = np.full_like(x, np.inf, dtype='f')
    p = a
    for t in np.linspace(.125, 1, 8):
        q = (1-t)**2*a+2*t*(1-t)*b+t*t*c
        dx, dy = q-p
        u, v = x-p[0], y-p[1]
        f = np.clip((u*dx+v*dy)/(dx*dx+dy*dy), 0, 1)
        best = np.minimum(best, (u-f*dx)**2+(v-f*dy)**2)
        p = q
    return np.sqrt(best)


def end_fade(x, y, a, b):
    """Fade wheel marks along the approach, before the two ruts can join at an end."""
    u, v = b[0]-a[0], b[1]-a[1]
    along = ((x-a[0])*u+(y-a[1])*v)/np.hypot(u, v)
    return smooth(.1, 2.72, along)


def routes(x, y, grain, broken):
    drive, foot, tyre = (np.zeros_like(x) for _ in range(3))
    for ways, band in ((ACCESS, drive), (WALKS, foot)):
        for a, b, c, width in ways:
            lo, hi = np.min([a, b, c], axis=0)-4, np.max([a, b, c], axis=0)+4
            cells = (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])
            if not cells.any():
                continue
            d = distance(x[cells], y[cells], [a, b, c])
            g = grain[cells]
            w = d+.39*g+.13*broken[cells]
            band[cells] = np.maximum(band[cells], smooth(.77*width, .19*width, w))
            if ways is ACCESS:
                edge = end_fade(x[cells], y[cells], a, b)*end_fade(x[cells], y[cells], c, b)
                pressure = np.clip(.85+.44*broken[cells]+.24*g, .17, 1.)
                mark = smooth(.38, .046, abs(d+.12*g-.83))
                tyre[cells] = np.maximum(tyre[cells], mark*edge*pressure)
    return drive, foot, tyre


def plot_edge(x, y, x0, y0, x1, y1):
    """Rounded headlands with a soft perimeter, in approximate metres."""
    w, h = (x1-x0)*.5, (y1-y0)*.5
    u, v = (x-x0)/w-1., (y-y0)/h-1.
    return ((u**4+v**4)**.25-1.)*min(w, h)


def terrain(x, y, parish=False):
    """Return grade delta, linear grass colour, soil, gravel, moisture and plant cover."""
    x, y = (np.asarray(v, 'f') for v in (x, y))
    broad = noise(x, y, 10., 83)
    clump = noise(x, y, 3.1, 46)
    broken = noise(x, y, 1.15, 207)
    fleck = noise(x, y, .31, 439)
    grain = .62*broken+.43*fleck+.28*clump
    fade = envelope(x, y)
    u = x-road(y)
    v = y-lane(x)
    drive, foot, tyre = routes(x, y, grain, broken)
    west = smooth(-2.75, -3.46, u)
    channel = 3.26+.28*np.sin(x*.51)+.16*np.sin(.84*x)+.14*clump
    ditch = smooth(1.14, .21, abs(v-channel)+.13*grain)*west
    fan = smooth(497, 509, x)
    d = abs(v+.12*clump+.07*broken)
    rim = smooth(2.55+fan*1.41, 1.03+fan*1.56, d+.58*grain)*west
    rut = abs(d-(.83+.06*np.sin(x*.57)+.43*fan))
    wheel = smooth(.45, .117, rut+.052*fleck)*west
    # Tyres disturb the shop gravel in arcs. The shelter remains on its slab.
    sweep = abs(np.hypot(x-516.8, (y-495.4)*.74)-4.91)
    turn = smooth(.37, .06, abs(sweep-.75)+.11*grain)*smooth(518, 519, x)
    verge = smooth(5.9, 3.27, abs(u)+.57*grain)
    lot = smooth(1.6, -.54, rectangle(x, y, 518, 486.9, 528, 504.5)+grain*.67)
    yards = np.zeros_like(x)
    for site in [(462, 440, 477, 452), (481, 438, 501, 442), (459, 475, 473, 482),
                 (546, 481, 559, 497), (538, 521, 557, 535), (450, 568, 472, 578)]:
        edge = plot_edge(x, y, *site) if parish else rectangle(x, y, *site)
        yards = np.maximum(yards, smooth(2.8, -1., edge+grain*1.24))
    wall = rectangle(x, y, 437., 509., 503., 555.)
    church = smooth(1., -1., wall)
    foundation = np.full_like(x, 100.)
    for site in PADS:
        foundation = np.minimum(foundation, rectangle(x, y, *site))
    toe = smooth(1.57, .03, foundation+.43*grain)
    cultivated, rows = np.zeros_like(x), np.zeros_like(x)
    for x0, y0, x1, y1, slope, spacing in BEDS:
        q = y-slope*(x-(x1+x0)/2)
        if parish:
            edge = plot_edge(x, q, x0, y0, x1, y1)+.93*clump+.54*grain+.74*broad
            bed = smooth(1.46, -1.32, edge)
        else:
            bed = smooth(.66, -.22, rectangle(x, q, x0, y0, x1, y1)+.36*grain)
        across = x+.11*y+.09*clump+.027*broken
        rows += bed*(.5+.5*np.cos(2*np.pi*across/spacing))
        cultivated = np.maximum(cultivated, bed)

    # Mown swathes follow local plot orientation. Overgrown banks, sunburnt high
    # ground and wet hollows are continuous between lawns.
    stripe = y+np.where(x<500, .095, -.131)*x+.22*clump+.34*broad
    mow = np.sin(stripe*2.15)*(.28+.64*church+.18*clump)
    bank = smooth(5.6, 2.25, abs(v))*(1-rim)*west
    worn = np.maximum(drive, rim)
    soil = np.clip(.54*worn+.57*np.maximum(wheel, tyre)+.81*foot+.55*yards+.52*toe
                   +.64*cultivated+.25*bank+.42*ditch+.37*verge
                   +.39*grain+.14*clump+.11*fleck-.06, 0, 1)
    gravel = np.clip(.93*lot+.58*yards+.78*rim*fan+.53*foot+.26*drive+.78*verge
                     +.19*grain+.13*clump-.065, 0, 1)
    wet = np.clip(ditch+.97*wheel*(1-.44*fan)+.73*tyre+.25*toe+.14*verge+.31*lot*turn
                  +.21*broken+.24*clump-.12, 0, 1)
    bare = np.maximum.reduce([worn, foot, lot, yards, toe, verge*.53])
    wild = np.clip(.56+.31*clump+.26*broken+.21*fleck+.54*bank+.2*verge-.41*church, 0, 1)
    cover = wild*(1-bare)**2*(1-cultivated)*(1-wet*.63)*fade

    if parish:
        # Resting plots have stubble growing back through the furrows.
        cover += cultivated*(.37+.21*clump)*(1-bare)*fade
        soil = np.maximum(0., soil-.36*cultivated*(1-bare))
        soil *= 1-.36*church*foot
        gravel *= 1-.61*church*foot

    # The road crown, gravel approaches, wall foundations and buildings retain
    # their original levels. The drain and wheel depressions have true depth.
    fixed = smooth(4.9, 7.8, np.abs(u))*smooth(.44, 3.41, foundation)
    fixed *= smooth(.94, 2.9, abs(wall))*(1-lot)*smooth(.32, .86, 1-foot)
    fixed *= 1-smooth(501, 505, x)*smooth(5, 3.8, abs(v))*west
    fold = (.38*broad+.16*clump+.057*broken+.018*fleck)*(1-.86*church)
    terrace = .53*np.exp(-((x-449-.12*(y-450)-1.7*clump)/6.8)**2)
    terrace -= .61*np.exp(-((x-573+.16*(y-520)-1.8*broad)/7.3)**2)
    grade = (fold+terrace*(1-church))*(1-.91*bare)*(1-.93*bank)
    grade += .13*bank-.26*ditch-.092*wheel-.058*tyre+.082*rows-.034*cultivated
    grade += (.042*grain+.013*fleck)*(1-lot)
    # Preserve the church's walk and tombstones at their original elevations.
    grade *= fade*fixed*(1-church)

    hay = smooth(561, 571, x+2*broad)*smooth(494, 514, y)
    dry = np.clip(.27+.45*broad+.26*clump+.21*grain+.23*grade+.24*bank-.49*wet-.15*church+.56*hay, 0, 1)
    tone = np.stack([.073+.207*dry, .182+.062*dry, .042+.032*dry], axis=-1)
    mass = .91+.2*broken+.18*fleck+.15*clump+.164*mow-.23*wet-.19*toe
    mass += .137*hay*np.sin((x+.07*y+.19*clump)*4.9)
    tone *= mass[..., None]
    tone *= (1-cultivated*.42+rows*.16)[..., None]
    return (grade.astype('f'), tone.astype('f'),
            np.stack((soil, gravel, wet, cover), axis=-1).astype('f'))


class FineGrade:
    """Bilinear detail samples over the original continuous metre grid."""
    def __init__(self, base, delta):
        self.base, self.delta = base, delta
        self.rate = (len(delta)-1)/(HI-LO)

    def at(self, x, y):
        z = elevations(self.base, x, y)
        u, v = (x-LO)*self.rate, (y-LO)*self.rate
        last = len(self.delta)-1
        dz = elevations(self.delta, np.clip(u, 0, last-1.e-4), np.clip(v, 0, last-1.e-4))
        return z+np.where((u > 0) & (v > 0) & (u < last) & (v < last), dz, 0.)
