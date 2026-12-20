"""Encode the exact fixed 64 m Vale study window from tread_trace.cpp for offline import."""

from pathlib import Path
import sys

SIDE = 1024


def encode(folder: Path):
    from PIL import Image

    data = (folder / "mask.rgba").read_bytes()
    if len(data) != SIDE * SIDE * 4 or data[3::4] != bytes([255]) * (SIDE * SIDE):
        raise ValueError("Expected one opaque 1024 x 1024 RGBA8 window")
    mask = Image.frombytes("RGBA", (SIDE, SIDE), data).convert("RGB")
    if mask.getextrema()[0][0] == 255:
        raise ValueError("No pressure recorded")
    # The study window must contain the whole route. The runtime can use adjacent pages.
    for i in range(SIDE):
        for edge in ((i, 0), (i, SIDE - 1), (0, i), (SIDE - 1, i)):
            if mask.getpixel(edge) != (255, 0, 0):
                raise ValueError("Clipped study window")
    with (folder / "Tread.png").open("xb") as out:
        mask.save(out, format="PNG")


if __name__ == "__main__":
    encode(Path(sys.argv[1]))
