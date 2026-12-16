"""Survey in east/north metres for the Mill Lane look study. No sim writes."""
import json
from pathlib import Path
import numpy as np

PLAN = json.loads(Path(__file__).with_name('mill_site.json').read_bytes())
LO, HI = PLAN['extent_m']


def road(y):
    return np.interp(y, [431, 501, 563, 613], [517, 513, 505, 495])


def lane(x):
    return np.interp(x, [391, 457, 509], [491, 502, 501])+.17*np.sin((x-509)*.23)


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def envelope(x, y):
    return smooth(0, 8, np.minimum(np.minimum(x-LO, HI-x), np.minimum(y-LO, HI-y)))


def relief(x, y):
    """Sink the wheel bed under the verge, a shallow wet ditch against the bank.
    Leave the stone wall, gate lip, road and all building pads seated.
    """
    u = y-lane(x)
    reach = envelope(x, y)*smooth(508, 501, x)*smooth(509, 507, y)
    drain = 3.12+.21*np.sin(x*.49)+.23*np.sin(x*.77)
    return reach*(.26*np.exp(-((u+2.9)/1.17)**2) + .3*np.exp(-((u-5.0)/1.14)**2)
                  -.42*np.exp(-((u-drain)/.87)**2)-.13*np.exp(-(u/1.9)**2))


def fields(x, y):
    """Rough grass, loam, gravel and damp wheel paths. All distances in metres."""
    u = x-road(y)
    v = y-lane(x)
    # Irregular erosion on the outside of the bend and the sides of the fan.
    grain = (.087*np.sin(7.3*x+.59*y)*np.sin(y*5.31)
             +.083*np.cos(x*2.6-y*3.3)+.082*np.sin(15*y+7*x))
    spread = smooth(499, 509, x)
    w = np.abs(v+grain*.58)
    shoulder = smooth(2.31+1.7*spread, 1.13+1.2*spread, w)
    tracks = np.abs(w-(.78+.056*np.sin(x*.52)+.37*spread))
    tyre = smooth(.49+.15*spread, .055, tracks)
    earth = shoulder*(.53+.37*tyre+.1*np.sin(x*2.16+y*.39))
    grit = .58*smooth(496, 506, x)*shoulder
    moisture = tyre*smooth(505, 500, x)*(.54+.36*np.sin(x*.87+y*.77))
    drain = 3.12+.21*np.sin(x*.49)+.23*np.sin(x*.77)
    moisture += smooth(.98, .19, np.abs(v-drain))*smooth(508, 501, x)
    west = smooth(-2.7, -3.25, u)
    edge = smooth(4.64, 3.15, np.abs(u)+grain+.24*np.sin(y*.62))
    # The shop forecourt fans out into a service entrance past the shop.
    lot = (smooth(4.58, 5.08, u)*smooth(527, 525, x+grain)
           *smooth(485.5, 487.3, y+grain)*smooth(505.7, 504.1, y+grain))
    foot = smooth(1.1, .35, np.abs(y-494.84+grain))*lot
    earth = np.maximum(earth*west, edge*.67)
    gravel = np.maximum(np.maximum(grit*west, edge*.54), lot*(1-.32*foot))
    return np.clip(np.stack([earth, gravel, moisture*west, envelope(x, y)], axis=-1), 0, 1)


def elevations(h, x, y):
    """Bilinear height samples for roots and small details."""
    if hasattr(h, 'at'):
        return h.at(x, y)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError('Non-finite coordinates')
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    if np.any((i < 0) | (j < 0) | (j+1 >= h.shape[0]) | (i+1 >= h.shape[1])):
        raise ValueError('Ground samples out of range')
    a, b = x-i, y-j
    return ((1-a)*h[j, i]+a*h[j, i+1])*(1-b) + ((1-a)*h[j+1, i]+a*h[j+1, i+1])*b


def roots():
    """Plant individual trees and shrubs in groups, with gaps at the existing gates."""
    rng = np.random.default_rng(6538)
    for x, y, height, stock in PLAN['trees']:
        yield (x, y, height, stock, rng.uniform(0, np.pi*2))
    for start, end, scale in PLAN['hedges']:
        a, b = np.array(start), np.array(end)
        d = np.linalg.norm(a-b)
        phase = rng.uniform(0, 6)
        for t in np.arange(0, d, 1.06):
            if rng.random() < .12:
                continue
            offset = .29*np.sin(t*.64+phase)+rng.normal(0, .21)
            x, y = a+(b-a)*t/d+np.array([a[1]-b[1], b[0]-a[0]])*offset/d
            height = scale*rng.uniform(.65, 1.28)
            stock, angle = int(rng.integers(3, 6)), rng.uniform(0, 6.28)
            if x < 509 and abs(y-lane(x)) <= max(2.8, 2.15+.42*height):
                continue
            yield x, y, height, stock, angle
