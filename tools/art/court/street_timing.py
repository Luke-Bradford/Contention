"""Timeline shared by the silent plates, audio cues and review controls."""

BEATS = dict(road=24, verge=52, facade=84, fall=96)
FPS = 24
FRAMES = 192
HOLD = 185
REGION = (336, 104, 640, 512)  # Pixel border at 150 m, including shadow travel


def plate(frame):
    if not 0 <= frame < FRAMES:
        raise ValueError(frame)
    if frame < BEATS["road"]:
        return 0
    if frame >= HOLD:
        return FRAMES - 1
    return frame
