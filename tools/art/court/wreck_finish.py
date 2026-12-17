"""Run 13 vehicle geometry and heat stains, in metres. No engine or game state."""
import numpy as np

# Run 13 Blender (forward, left) coordinates of engine covers and hatch mouths.
DECK = {
    'mbt': [(-2.54, -.69), (-2.54, .69), (2.009, -.721)],
    'ifv': [(1.74, .87), (1.62, -.82), (-2.35, .53)],
    'apc': [(.1, .745), (-2.55, -.51), (-2.55, .51)],
    'ltv': [(1.93, -.17), (-1.30, 0)],
}


def kit(p):
    """The importer negates Y and the battle subsequently yaws the kit by -90 degrees."""
    return np.asarray(p)[..., [1, 0, 2]] * [1., -1., 1.]


def heat_sources(family, ring, moving, stripped):
    x, y, _ = ring
    if moving:
        if family in ('ltv', 'apc'):
            return [(x, y)]
        d, w = (.34, .57) if family == 'mbt' else (.44, .40)
        return [(x-d, y-w), (x-d+.35, y+w)]
    deck = DECK[family]
    return [(x, y), *deck] if stripped else deck


def refine(triangles, span=.24):
    """Bisect long edges for paint samples. Carry UV and tint along those same edges."""
    finished = []
    for _ in range(14):
        edges = triangles[:, [1, 2, 0], :3] - triangles[:, :, :3]
        distance = (edges * edges).sum(axis=2)
        long = distance.max(axis=1) > span**2
        finished.append(triangles[~long])
        if not long.any():
            return np.concatenate(finished)
        i = distance[long].argmax(axis=1)
        a, b, c = triangles[long][np.arange(len(i))[:, None],
                                  (i[:, None] + [0, 1, 2]) % 3].transpose(1, 0, 2)
        m = (a+b)*.5
        triangles = np.concatenate([np.stack((a, m, c), 1), np.stack((m, b, c), 1)])
    raise ValueError('Oversized vehicle plate')


def smooth(lo, hi, x):
    t = np.clip((x-lo)/(hi-lo), 0., 1.)
    return t*t*(3-2*t)


def finish(xyz, base, up, mouths, roof, stripped, phase, running):
    """Black vent streaks through retained paint. Hotter plates oxidise and catch pale ash."""
    x, y, z = xyz.T
    # Low frequency stains run down the plates, small flakes follow the rough steel.
    streak = np.sin(4.9*x+2.6*y+phase + np.cos(4*y-z)) * np.cos(3*y+z-2.25*x)
    flake = .55*np.sin(14*x+8*y-7*z+phase) + .45*np.cos(21*y-11*x+19*z)
    fleck = np.sin(39*x-11*y+22*z)*np.sin(25*y-35*z)
    d = np.minimum.reduce([np.hypot(.83*(x-u), y-v) for u, v in mouths])
    d += .14*streak + .095*flake
    high = smooth(roof-1.3, roof-.15, z)
    heat = (1-smooth(.18, 1.6, d))*(.34+.66*high)
    soot = (1-smooth(.18, .69, d))*high
    rust = smooth(.13, .62, .39*streak+.25*flake+.19*fleck + .32*heat + (.29 if stripped else 0))
    ash = smooth(.05, .65, .36*flake-.31*streak+.19*fleck + .45*heat + (.19 if stripped else -.10))
    ash *= smooth(.27, .84, up)*high
    if running:
        ash *= .19
        rust = np.clip(rust + (.23 if stripped else 0), 0, 1)
    def mix(a, b, weight):
        return a + (b-a)*weight[:, None]
    steel = np.array([.032, .030, .028])
    oxide = np.array([.263, .085, .028])
    chalk = np.array([.44, .425, .38])
    carbon = np.array([.008, .007, .006])
    c = mix(base, steel, np.clip((.63 if stripped else .08)+.56*heat, 0, 1))
    c = mix(c, oxide, rust*(.92 if stripped else .56))
    c = mix(c, chalk, ash*(.89 if stripped else .52))
    c = mix(c, carbon, .98*soot)
    return np.clip(c*(.92+.12*flake+.09*fleck)[:, None], .004, .9)
