"""Local axes and atlas geometry for the street dust plates."""

import numpy as np

WIDTH, HEIGHT = 128, 16
SPAN, RISE = 16.0, 7.2
N = 64
TILE = WIDTH * 2
CUES = ("road", "verge")
WIND = np.array([0.36, 0.91, 0.0])
DX = SPAN / WIDTH
DZ = RISE / HEIGHT


CUTS = (0, 2, 6, 10, 16)
FAR_WIDTH = 64
