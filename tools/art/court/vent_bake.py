"""Bake a periodic 3D curl field and a soot channel for the hit wisp."""
from hashlib import sha256
import json
from pathlib import Path
import sys

NAME = 'Vent'
SIZE = 64
DIMS = {NAME: (SIZE,)*3}
RELEASE = Path(__file__).with_name('vent_release.json')
FILES = ('T_Vent.png', *(f'Install/Content/Bench/Court/Vent/{k}_Vent.uasset' for k in 'MTV'))


def check(folder, *, source_only=False):
    """A fresh rebuild has only the source sheet. A delivery needs all four."""
    pins = json.loads(RELEASE.read_bytes())['sha256']
    if set(pins) != set(FILES):
        raise ValueError('Incorrect vent manifest')
    for name in (FILES[:1] if source_only else FILES):
        if sha256((folder/name).read_bytes()).hexdigest() != pins[name]:
            raise ValueError('Unexpected vent file '+name)


def field():
    import numpy as np

    # Use Fourier derivatives of a vector potential. The solenoidal warp
    # stretches filaments without adding a source at each noise peak.
    d = np.fft.fftfreq(SIZE)*SIZE
    z, y, x = np.meshgrid(d, d, d[:SIZE//2+1], indexing='ij')
    k2 = x*x+y*y+z*z
    band = (1.-np.exp(-k2/5.))*np.exp(-k2/420.)
    shape = band*(1.+k2)**(-11./12.)
    shape[k2 >= (SIZE//2)**2] = 0.
    rng = np.random.default_rng(907916)

    def spectrum():
        return np.fft.rfftn(rng.standard_normal((SIZE,)*3))*shape

    def encode(s):
        a = np.fft.irfftn(s)
        return np.rint(127.5+127.5*np.tanh(a*(.58/a.std()))).astype(np.uint8)

    a, b, c = [spectrum()/np.sqrt(1.+k2) for _ in range(3)]
    flow = [encode(1j*s) for s in (y*c-z*b, z*a-x*c, x*b-y*a)]
    return np.stack([*flow, encode(spectrum())], axis=-1)


def bake(folder):
    from PIL import Image

    sheet = folder/f'T_{NAME}.png'
    data = field().reshape(8, 8, SIZE, SIZE, 4).transpose(0, 2, 1, 3, 4)
    with sheet.open('xb') as output:
        Image.fromarray(data.reshape(8*SIZE, 8*SIZE, 4)).save(output, format='PNG')


if __name__ == '__main__':
    bake(Path(sys.argv[1]))
