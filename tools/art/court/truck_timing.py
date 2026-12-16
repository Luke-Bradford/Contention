"""Presentation timeline in frames for one fictional cargo body. No combat rules."""
from math import exp, sin, sqrt

FPS = 24
CONTACT = 23
IGNITION = 54
FALL = 81
END = 168
POINT = (-1.74, -1.27, 2.56)
DOMAIN = (-1.65, -1.4, 3.75)
SPAN = 7.5
RESOLUTION = 120


def smooth(frame, start, end):
    x = min(1., max(0., (frame-start)/(end-start)))
    return x*x*(3-2*x)


def spring(frame):
    t = max(0, frame-CONTACT)/FPS
    return sin(14*t)*exp(-3.6*t)


def arc(frame, start, p, velocity, floor=.04):
    """Ground contact is continuous. One reduced rebound, then slide to a stop."""
    x, y, z = p
    vx, vy, vz = velocity
    t = max(0, frame-start)/FPS
    g = 9.81
    speed = sqrt(vz*vz+2*g*(z-floor))
    flight = (vz+speed)/g
    bounce = .20*speed
    after = max(0., t-flight)
    travel = min(t, flight)+.15*(1-exp(-3*after))
    h = z+vz*t-.5*g*t*t if t < flight else floor+bounce*after-.5*g*after*after
    return (x+vx*travel, y+vy*travel, max(h, floor)), min(t, flight+2*bounce/g)


def fragment(frame):
    return arc(frame, FALL, (-1.32, -1.56, 2.35), (.49, -1.21, .3), .058)[0]


LAND = next(f for f in range(FALL, END) if fragment(f)[2] < .09)
SPOT = fragment(END)
COVER_FRAMES = (1, CONTACT, IGNITION+7, FALL, LAND+6, END-23)


def sources():
    # Each inflow is (world position, extent, first frame, last frame, fuel, smoke).
    yield POINT, .33, CONTACT, CONTACT+2, 1.6, .8
    yield (-1.76, -1.49, 2.32), .28, CONTACT, IGNITION+6, 0., .55
    for i, (x, y, z) in enumerate(((-1.84, -.86, 2.03), (-1.46, -1.13, 2.15),
                                    (-2.17, -1.14, 2.15), (-1.62, -1.08, 2.66),
                                    (-1.08, -.92, 2.23), (-2.55, -.95, 2.08),
                                    (-2.1, -.14, 2.21), (-.72, -.7, 2.06))):
        yield (x, y, z), .22+.04*(i % 3), IGNITION+i*8, END, 1.34, .43
    for i in range(3):
        yield (SPOT[0]-.22*i, SPOT[1]+i*.05, .13), .13, LAND+4*i, END, .83, .13
