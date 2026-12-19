"""Sample the authored track under the art probe, in Unreal centimetres."""

from array import array
from pathlib import Path
import sys

from bough_field import Surface
from brew_track import surface


def write(dest, *, strip=surface):
    ground = Surface(strip()[0])
    data = array('f', (100 * ground.height(i * .05, j * .05)
                       for j in range(-200, 201) for i in range(-200, 201)))
    if sys.byteorder != 'little':
        data.byteswap()
    with dest.open('xb') as out:
        data.tofile(out)


if __name__ == '__main__':
    write(Path(sys.argv[1]))
