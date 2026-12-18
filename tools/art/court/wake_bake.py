"""Build four evolving exhaust strips for the #1062 rocket and missile trail."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from mg_output import release

WIDTH, LENGTH = 128, 512
SEEDS = (145, 1031, 1062, 1081)


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def strip(seed):
    """Advect a bundle of filaments in cross-sections along V, then integrate along Z."""
    rng = np.random.default_rng(seed)
    v = (np.arange(LENGTH)[:, None]+.5)/LENGTH
    u = (np.arange(WIDTH)[None, :]+.5)/WIDTH-.5

    def wave(cycles, count=1):
        # Random phases and non-integral frequencies, with weaker short wavelengths.
        return sum(a*np.sin(v*rng.uniform(.7, 1.3, count)*(2*np.pi*cycles*f)
                            + rng.uniform(-np.pi, np.pi, count))
                   for f, a in ((1., .6), (2.1, .31), (4.5, .17), (9.1, .083), (18., .036)))

    n = 128
    # Uniform probability steps through a Gaussian jet. Retain the outlying wisps.
    r = np.sqrt(-2.*np.log((np.arange(n)+.5)/n))
    phi = np.arange(n)*np.pi*(3.-np.sqrt(5.))+1.2*wave(1.2)
    x = .123*r*np.cos(phi)+.033*wave(3., n)
    z = .123*r*np.sin(phi)+.033*wave(3., n)
    mass = rng.uniform(.35, 1.65, n)*(1.+.55*wave(4., n))
    bend = wave(1.4)
    fold = wave(3.8)
    density = wave(2.1)
    # Independent shear layers curl the outer filaments around a denser core.
    vortices = [(rng.uniform(-.22, .22)+.115*wave(1.6),
                 rng.uniform(-.22, .22)+.115*wave(1.6),
                 rng.uniform(.06, .145), (-1)**j*(.6+.57*wave(2.6))) for j in range(9)]
    # A smooth overlap in the middle third keeps the joins from reading as beads.
    edge = smooth(.052, .174, .5-abs(u))*smooth(.046, .365, np.minimum(v, 1.-v))

    def project(t):
        plume = np.zeros_like(edge)
        width = .019+.013*t
        centres = x+(.053+.093*t)*bend+(.016+.056*t)*fold
        for line, load in zip(centres.T, mass.T):
            plume += load[:, None]*np.exp(-.5*((u-line[:, None])/width)**2)
        plume *= .123/(n*width)
        # The engine grows, moves and fades each segment. Here only its structure evolves.
        tau = plume*(1.95-.86*t)*np.clip(1.+(.31+.8*t)*density, .05, 1.75)
        return edge*(1.-np.exp(-tau))

    fields = [project(0.)]
    for step in range(1, 10):
        vx, vz = 0., 0.
        for cx, cz, radius, strength in vortices:
            dx, dz = x-cx, z-cz
            spin = strength*(.31/(1.+(dx*dx+dz*dz)/radius**2))
            vx, vz = vx-dz*spin, vz+dx*spin
        x, z = x+vx, z+vz
        if step in (4, 9):
            fields.append(project(step/9.))
    # A, G, B are optical coverage from fresh to dispersed. R is a soft skylight term.
    fresh, loose, thin = fields
    light = np.clip(.96-.29*fresh-.05*loose+.045*fold, .42, 1.)
    return np.rint(255.*np.stack((light, loose, thin, fresh), axis=-1)).astype('u1')


def bake(folder):
    with release(folder) as out:
        image = np.concatenate([strip(seed) for seed in SEEDS], axis=1)
        Image.fromarray(image).save(out/'T_Wake.png')


if __name__ == '__main__':
    bake(Path(sys.argv[1]))
