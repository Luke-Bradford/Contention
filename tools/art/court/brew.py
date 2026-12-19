"""Playback of the one-shot layer on the existing Hull907 instance."""
from math import isfinite, log1p, tau

import hull_fire

NAME = 'Brew'
SIDE = 64
FRAMES = 48
TILES = 16
DIMS = {NAME: (SIDE*4, SIDE*4, SIDE*3)}
SLOTS = {NAME: hull_fire.SLOTS[hull_fire.NAME]+('BurstFrame', 'BurstAngle', 'BurstScale')}
END = 2.25


def event(seconds, phase, *, brewed):
    """Append these three controls to the wreck. Frame zero is valid. Scale zero disables."""
    if (not isfinite(seconds) or seconds < 0. or not 0. <= phase <= 1.
            or not isinstance(brewed, bool)):
        raise ValueError('Invalid ignition event')
    if not brewed or seconds >= END:
        return (0., 0., 0.)
    # Use the wreck's saved phase. Keep all draws in the original sim and
    # presentation streams untouched. Negative scale mirrors the vent pattern.
    speed = 5.+3.*((phase*17.) % 1.)
    frame = (FRAMES-1)*log1p(speed*(seconds/END))/log1p(speed)
    width = .81+.19*((phase*11.) % 1.)
    return (frame, phase*tau, -width if phase < .5 else width)
