"""One instanced gas box at a Wreck13 Fire socket. World axes and metres."""
from math import floor, hypot, isfinite, sqrt

NAME = 'HullFire'
SIZE = (48, 40, 48)
DIMS = {NAME: tuple(n*4 for n in SIZE)}
TILES = 16
WIDTH = 8.1
HEIGHT = 14.4
DROP = .18
MAX_LEAN = .8
SLOTS = {NAME: ('Cycle', 'Heat', 'LeanX', 'LeanY', 'Sky', 'Drift', 'Oil', 'SunX', 'SunY', 'Bottom', 'Top')}


def placement(socket_m, lean):
    """The cube encloses the full sheared plume even while the tip is still rising."""
    if (len(socket_m) != 3 or len(lean) != 2 or not all(map(isfinite, (*socket_m, *lean)))
            or hypot(*lean) > MAX_LEAN+1e-7):
        raise ValueError('Invalid fire placement')
    dx, dy = lean
    x, y, z = socket_m
    rise = HEIGHT*.5-DROP
    centre = (x+dx*rise, y+dy*rise, z+rise)
    scale = (WIDTH+HEIGHT*abs(dx), WIDTH+HEIGHT*abs(dy), HEIGHT)
    return centre, scale


def cue(socket_m, seconds, phase, heat, wind, rise_mps, light, *, oil, bottom, top, sky, sun):
    """Sample the presenter's levels. Times and phase stay with the wreck through culling."""
    if (len(wind) != 2 or len(sun) != 2 or not all(map(isfinite, (
            seconds, phase, heat, *wind, rise_mps, oil, bottom, top, sky, *sun)))
            or seconds < 0. or rise_mps <= 0. or not 0. <= bottom <= top <= HEIGHT
            or not all(0. <= v <= 1. for v in (phase, heat, oil, sky)) or hypot(*sun) > 1.000001):
        raise ValueError('Invalid wreck fire state')
    speed = max(rise_mps, hypot(*wind)/MAX_LEAN)
    lean = (wind[0]/speed, wind[1]/speed)
    centre, scale = placement(socket_m, lean)
    # Two periods prevent a short repeat across the flame and column.
    hot = (phase + seconds*((.92+.16*phase)/2.5)) % 1.
    drift = (phase + seconds*((1.05-.10*phase)*12./64.)) % 1.
    controls = (hot, heat, *lean, sky, drift, oil, *sun, bottom, top)
    if len(light) != 64:
        raise ValueError('Expected 64 pulses')
    f = hot*64
    frame = floor(f)
    t = f-frame

    def blend(key):
        v = light[frame][key]
        return v+t*(light[(frame+1)%64][key]-v)

    # Relative to the Fire socket. Reuse the battle light pool.
    gain = blend('gain')
    altitude = blend('rise')
    if not .75 <= gain <= 1. or not 0. < altitude < 1.:
        raise ValueError('Invalid firelight record')
    dz = SIZE[2]*.085*(.42+.58*sqrt(heat))*altitude-DROP
    lamp = tuple(p+d*dz for p, d in zip(socket_m, (*lean, 1.)))
    return centre, scale, controls, lamp, gain*heat
