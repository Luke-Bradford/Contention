"""Staging reference for #1062. Metres and seconds. No dependency on game state."""
from math import atan2, cos, dist, floor, hypot, radians, sin
from random import Random


def segment(age, spacing, seed, wind, wake):
    """Use the ranges from TrailPuff and LayTrail. This fixture has its own random stream."""
    rng = Random(seed)
    uniform = rng.uniform
    start = .7*uniform(.8, 1.25)
    end = start*5.*uniform(.75, 1.3)
    extra = max(0., spacing*2.4*uniform(1., 1.25)-start)
    life = 10.*uniform(.8, 1.2)
    if not 0. <= age < life:
        return None
    t = age/life
    width = end+(start-end)*(1.-t)**2
    fade = .055 if wake else .25
    alpha = uniform(.22, .4)*min(1., age/fade)*(1.-t)
    shade = uniform(.85, 1.1)
    yaw = radians(uniform(-6., 6.))
    drift = wind*uniform(.7, 1.)
    delta = (age*uniform(-.1, .1), age*(drift+uniform(-.1, .1)), age*uniform(.05, .25))
    return delta, width, extra, yaw, shade, alpha, rng.randrange(4), t


def guided_age(now, at, span, hz, interpolate):
    """Fixed flight from time zero. Compare Now stamping against a same-frame release."""
    elapsed = now-at*span
    if not hz or elapsed < 0.:
        return elapsed
    # Compare timestamps directly near a frame edge. Subtracting the crossing
    # before multiplying can put an exact boundary on the wrong side of floor.
    frames = floor(elapsed*hz)
    crossing = at*span
    if crossing+(frames+1)/hz <= now:
        frames += 1
    elif crossing+frames/hz > now:
        frames -= 1

    # The game evaluates a new segment once, on its first eligible update.
    first = now-frames/hz
    born = first
    if interpolate:
        head = min(1., first/span)
        offset = min(1./hz, max(0., (head-at)*span))
        born = first-offset
    return now-born


def line(eye, pitch, age, wake, wind=2., spacing=1.5, count=64, seed=916, hz=0, interpolate=False):
    """Broadside at 250 m/s. Age is time since the motor crossed X = 0."""
    span = count*spacing/250.
    for j in range(count):
        x = (j+.5-count/2.)*spacing
        dt = guided_age(age+.5*span, (j+1)/count, span, hz, interpolate)
        puff = segment(dt, spacing, seed+j, wind, wake)
        if puff is None:
            continue
        (dx, dy, dz), real, extra, yaw, shade, alpha, cell, t = puff
        pos = (x+dx, dy, 1.+dz)
        scale = .5+.5*min(5., max(1., dist(eye, pos)/40.))
        sx, sy = cos(yaw), -sin(yaw)*sin(pitch)
        length = (real+extra*min(1., hypot(sx, sy)))*scale
        rgb = (.55*shade, .55*shade, .53*shade)
        if wake:
            # #1062 enlarges both axes for readability. Extra neighbours now overlap.
            data = (*rgb, alpha/scale, cell, t)
        else:
            data = (*rgb, alpha, .5*(cell % 2), .5*(cell//2))
        yield pos, length, real*scale, atan2(sy, sx), data
