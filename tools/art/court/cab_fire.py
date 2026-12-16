"""Timeline and geometry of the optional burning take, in the parked truck's local frame."""
from math import sin
from bodywork_rules import FPS, HIT

START = HIT['door']
IGNITE = START+27
FINISH = 9*FPS
REACH_ROAD = 128
TAIL_START = IGNITE+5
TAIL_COUNT = FINISH-TAIL_START+1
TAIL_STEP = .13
TAIL_SIZE = (13., 9.1, 15.6)
TAIL_CENTRE = (-.25, -.85, 9.62)
# Upper-left x, y and width, height for fixed-view region renders.
RECT = {40: (640, 178, 640, 632), 150: (812, 382, 296, 308)}
SIZE = (9.0, 7.5, 13.5)
CENTRE = (1.65, -1.35, 6.75)
CELLS = 180
STEP = max(SIZE)/CELLS
FRAMES = FINISH-START+1
# Compact collision proxies for the folded roof, far side, rear wall and floor.
# The missing doorway and broken windscreen remain open in the solver.
PANELS = (
    ((2.46, .32, 3.09), (1.47, 1.44, .17), (.04, -.02, .0)),
    ((2.39, -.68, 2.96), (1.31, .69, .17), (.31, .12, .0)),
    ((2.62, 1.03, 2.35), (1.75, .2, 1.26), (0., 0., 0.)),
    ((1.83, -.04, 2.25), (.27, 2.1, 1.49), (0., 0., 0.)),
    ((2.76, 0., 1.64), (2.16, 2.24, .24), (0., 0., 0.)),
)
ROAD = (1.93, -2.08, .12)


def smooth(frame, lo, hi):
    v = min(1., max(0., (frame-lo)/(hi-lo)))
    return v*v*(3.-2.*v)


def lights(f):
    warm = smooth(f, IGNITE-4, IGNITE+12)
    fire = smooth(f, IGNITE+12, IGNITE+59)
    ground = smooth(f, REACH_ROAD, REACH_ROAD+12)
    flicker = 1.+.135*sin(.77*f)+.09*sin(.39*f)+.062*sin(1.73*f)
    return ((146*warm+383*fire)*flicker, 298*fire*(1.84-.88*flicker),
            53*ground*(1+.22*sin(.48*f)))


def inflows():
    """Visual cues for this take only. The fields are position, radius, first/last
    film frame and the fuel and density channels of a Blender volume."""
    yield (2.63, -.87, 2.26), .23, START+2, IGNITE+22, 0., .62
    yield (3.28, -.64, 2.33), .19, START+7, IGNITE+37, 0., .42
    for i, (pos, size) in enumerate((
        ((2.67, -.71, 2.1), .22), ((2.42, -.96, 2.32), .17),
        ((3.25, -.61, 2.22), .21), ((2.72, -1.19, 2.13), .21),
        ((3.51, -.65, 2.37), .17), ((3.08, -.09, 2.31), .23),
        ((2.27, -1.07, 2.28), .19), ((3.16, -1.09, 2.18), .22),
    )):
        yield pos, size, IGNITE+i*5, FINISH, 1.17+.14*(i % 3), .48
    yield ROAD, .12, REACH_ROAD, FINISH, .88, .18
    yield (2.29, -1.81, .13), .14, REACH_ROAD+14, FINISH, .95, .21
    yield (1.64, -2.32, .11), .095, REACH_ROAD+27, FINISH, .78, .15
