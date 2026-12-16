"""Placement and ground rules for the private churchyard study, in Vale metres."""
from math import ceil
import numpy as np

from mill_earth import noise
from mill_site import LO, HI, lane, road, smooth

# Elliptical beds. The last value is the bearing of the long axis in radians.
# Front gardens and small memorial beds stay away from the mapped gateway.
BORDERS = (
    (490.5, 490.1, 3.55, 1.28, -.23), (489.2, 493.1, 2.46, .96, .06),
    (487.3, 489.5, 1.02, .64, .8), (493.1, 488.5, 1.54, .77, -.35),
    (498.9, 480.2, 1.72, .73, -.12), (491.7, 440.49, 2.15, .62, -.05),
    (500.7, 440.36, .95, .59, -.3), (503.2, 445.6, 1.94, .68, 1.46),
    (491.3, 527.3, 1.84, .65, 1.48), (485.7, 525.3, 2.14, .79, -.14),
    (487.99, 513., .85, .47, -.04), (483.1, 516.63, .79, .44, .11),
    (497.92, 518., .75, .49, .13), (498.2, 521.55, .87, .51, -.17),
    (465.1, 516.6, .88, .42, -.07), (546.6, 505.4, 3.32, 1.09, -.06),
    (534.2, 526.8, 3.37, 1.12, .29), (521.9, 511.5, 2.71, .79, .03),
)


def wall_line(world):
    wall, = [f for f in world['features'] if f['id']=='wall_churchyard' and f['type']=='wall']
    line = np.asarray(wall['line'], dtype=float)
    if line.shape != (6, 2) or not np.isfinite(line).all() or np.any(np.linalg.norm(np.diff(line, axis=0), axis=1)<1):
        raise ValueError('Check the mapped churchyard boundary')
    return line


def runs(line):
    """Gently bowed bays on the original five runs. Do not join the gate ends."""
    rng = np.random.default_rng(407)
    for start, end in zip(line, line[1:]):
        d = end-start
        length = np.linalg.norm(d)
        out = np.array((-d[1], d[0]))/length
        n = ceil(length/4.7)
        stations = np.linspace(0, 1, n+1)
        stations[1:-1] += rng.uniform(-.07, .07, n-1)/n
        offsets = np.zeros(n+1)
        offsets[1:-1] = rng.uniform(-.125, .125, n-1)
        yield start + stations[:, None]*d + offsets[:, None]*out


def bed_mask(x, y, grain):
    bed = np.zeros_like(x, dtype='f')
    for u, v, a, b, angle in BORDERS:
        valid = (abs(x-u)<a*1.65) & (abs(y-v)<a*1.65)
        if not valid.any():
            continue
        dx, dy = x[valid]-u, y[valid]-v
        c, s = np.cos(angle), np.sin(angle)
        r = np.hypot((dx*c+dy*s)/a, (dy*c-dx*s)/b)
        bed[valid] = np.maximum(bed[valid], smooth(1.19, .81, r+.19*grain[valid]))
    return bed


def meadow(x, y, masks):
    """Get cover and height from land use. Keep mud on routes and in drainage."""
    soil, gravel, wet, cover = np.moveaxis(masks, -1, 0)
    large = noise(x, y, 8.7, 702)
    drift = noise(x, y, 2.4, 143)
    grain = noise(x, y, .47, 505)
    fray = .59*drift+.41*grain
    bank = (y-lane(x))
    inside = smooth(508., 510.2, y)*smooth(556., 554., y)*smooth(504., 501., x)
    verge = smooth(5.9, 2.6, abs(bank)+fray)*(x<509)
    dry = smooth(2.0, .12, abs(y-509)+fray)*(x<505)
    hedge = np.maximum(smooth(3.7, .6, abs(y-497)+fray)*(x<506),
                       smooth(3., .93, abs(y-513)+fray)*(x>519))
    ditch = smooth(1.42, .18, abs(bank-3.26-.25*drift)+.2*grain)*(x<507)
    overgrown = np.maximum.reduce([dry, hedge, verge*.83, smooth(.14, .91, large+.41*drift)*.72])
    field = inside*(.17+.61*dry)+(1.-inside)*(.52+.41*overgrown)
    way = smooth(.18, .65, gravel)+smooth(.49, .91, soil)
    bare = np.clip(way, 0., 1.)
    beds = bed_mask(x, y, fray)*(1-bare)
    frame = np.maximum(abs(x-496.2)/1.48, abs(y-490.35)/.68)
    beds = np.maximum(beds, smooth(1., .89, frame))
    cover = np.clip(.46*cover+.71*field+.23*fray, 0., 1.)*(1-bare)*(1-beds)
    cover *= smooth(3.66, 4.05, road(y)-x)+smooth(5.21, 5.86, x-road(y))
    # Keep the church path, door aprons and cultivation clear where the original
    # surface excluded all growth. Allow sedges right down to the drainage line.
    cover *= np.maximum(smooth(.003, .12, masks[..., 3]), ditch)
    damp = np.maximum(ditch*.87, np.clip((wet-.105)*1.18, 0., 1.))
    mud = np.maximum(damp*smooth(.08, .42, soil), ditch)
    soil = np.maximum.reduce([smooth(.13, .89, soil)*.94, .8*mud, .98*beds])
    gravel = smooth(.115, .97, gravel)*(1-beds)*(1-.83*mud)
    wet = np.clip(.083+.84*damp+.19*beds+.085*fray, 0., 1.)
    # The maintained lawn is cooler and shorter. Patches of straw survive on
    # the less accessible sides of the bank and along the hedge.
    straw = np.clip(.25+.26*large+.13*drift+.29*overgrown-.24*inside-.21*damp, 0., 1.)
    colour = np.array([.086, .111, .055])+straw[..., None]*[.128, .043, .019]
    colour *= (.99+.117*drift+.128*grain+.12*large)[..., None]
    height = (.10+.12*field+.32*overgrown+.21*ditch)*(.92+.25*fray)
    return colour, np.stack([soil, gravel, wet, cover], axis=-1), height, beds


def resurface(colours, masks):
    n = len(colours)
    axis = LO+(np.arange(n, dtype='f')+.5)*(HI-LO)/n
    height = np.empty((n, n), 'f')
    beds = np.empty_like(height)
    for start in range(0, n, 96):
        band = slice(start, start+96)
        x, y = np.meshgrid(axis, axis[band])
        rgb, material, height[band], beds[band] = meadow(x, y, masks[band])
        colours[band, :, :3] = rgb
        masks[band] = material
    return height, beds
