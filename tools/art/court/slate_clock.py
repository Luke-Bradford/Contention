"""One continuous camera. Clock offsets in the two existing art studies."""

from street_timing import BEATS, FPS
from house_clock import FPS as ROOM_FPS, HIT, FLAME, COUNT as ROOM_COUNT, ramp

LEAD = BEATS["facade"] - FPS
ROOM = 80
CUES = (BEATS["facade"] - LEAD, BEATS["fall"] - LEAD, ROOM + HIT)
COUNT = 10 * FPS
# Cache the unmoving edges. Contact flashes still affect the entire frame.
REGIONS = {40: (308, 0, 1120, 1024), 150: (678, 112, 590, 648)}


def cropped(frame):
    stage(frame)
    return frame >= CUES[0] and all(
        frame - t not in range(3) for t in (CUES[0], CUES[2])
    )


if FPS != ROOM_FPS or COUNT - ROOM > ROOM_COUNT:
    raise ValueError("Different street and room clocks")


def stage(frame):
    if type(frame) is not int or frame not in range(COUNT):
        raise ValueError("Film frame")
    return sum(frame >= cue for cue in CUES)


def scorch(frame):
    return ramp(frame - ROOM, FLAME, 165)
