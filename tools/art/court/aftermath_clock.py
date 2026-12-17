"""Staging cuts and locked views. The original film is 24 frames per second."""

from junction_clock import ANGLE, VIEWS, SKIES, FPS

# Contact frames in mesh order. Leave a frame for the symmetric audio
# filter and one for fading back after the last half-second tail (+4).
LANDINGS = (97, 96)
MIX_IN = min(LANDINGS) - 1
MIX_OUT = max(LANDINGS) + 4 + FPS // 2 + 1

START = 72
END = START + 3 * FPS
PATCH = {40: (692, 178, 444, 304), 150: (615, 254, 214, 182)}
ANGLES = {"street": ANGLE, "bend": 0.71, "reverse": -2.18}
CASES = ("aftermath", "parked", "burnt", "mobility")
LEAD_XYZ = (501.62, 585.26, 11.925)
STILLS = {
    f"{h}_{sky}_{view}_{case}.webp"
    for h in VIEWS
    for sky in SKIES
    for view in ANGLES
    for case in CASES
}
FILES = STILLS | {f"{h}.mp4" for h in VIEWS}
