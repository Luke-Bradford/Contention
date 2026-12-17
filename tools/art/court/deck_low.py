"""Low, side-on flame licks for the second deck socket. Read the original 3D gas grids."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from combat_atlas import bilinear, N, optical_depth, png, smooth, turbulence, X, Y
from deck_atlas import frames, load, RIM, TILE
from deck_fire import checked, digest
from deck_gas import SETUP


def low(density, gas, phase):
    # A side projection through the near bank of inlets. The main sheet looks
    # along the other axis. Keep low rolls of gas, with the rear source occluded.
    half = density.shape[0]//2
    depth = optical_depth(density[:half+2]*.067, 0)
    energy = ((gas[:half+2]**1.54)*np.exp(-depth)).sum(0).T
    p, q, g = turbulence(phase, 2702)
    x = (X+.5-128)/N
    z = (246-Y-.5)/N
    u = (density.shape[1]-1)*.5 + 64*x + .91*p + .66*g + 2.2*z
    v = 11.6 + 43*z + 1.49*q + .81*g - .73*p
    heat = bilinear(energy, u, v)*np.exp(.55*g+.36*p-.19*q)
    # Let separate fingers die out at different heights. The wavy foot and
    # clear border are baked in, independent of the material's depth fade.
    heat *= 1-smooth(.18, .52, z+.058*q+.037*g+.28*x*x)
    lip = .029*np.sin(41*x+2.7*p) + .018*np.sin(87*x+1.8*q)
    foot = smooth(-.008, .09, z+.041*q-.038*p+.032*g-.67*x*x+lip)
    a = RIM*foot*(-np.expm1(-.92*heat))
    peak = smooth(1.6, 6., heat)
    rgb = np.stack((.34+.66*smooth(.05, 1.45, heat),
                    .016+.214*smooth(.12, 3., heat)+.241*peak,
                    .004+.019*smooth(.1, 2.8, heat)+.06*peak), axis=-1)
    return np.dstack((rgb*a[..., None], a))


def frame(source, i):
    total = np.zeros((N, N, 4), 'f')
    # Phase-offset both the gas and the turbulence relative to the main loop.
    for k, w in frames('flame', (i+23) % TILE):
        density, gas = load(source, 'flame', k)
        total += w*low(density, gas, (k-SETUP['flame'][-1]+TILE-1)/TILE)
    total[..., :3] /= np.maximum(total[..., 3:], 1.e-7)
    if not np.isfinite(total).all():
        raise ValueError(i)
    return np.rint(255*np.clip(total, 0, 1)).astype('uint8')


def export(source, dest):
    kit = source/'Kit'
    reference = json.loads((HERE/'wreck_fire.json').read_bytes())
    if json.loads((kit/'wreck_fire.json').read_bytes()) != reference:
        raise ValueError('Deck release changed')
    name = 'wreck_flame.png'
    checked(kit/'Textures'/name, reference['sha256'][name])
    sheet = np.empty((N*8, N*8, 4), 'uint8')
    for i in range(TILE):
        y, x = divmod(i, 8)
        sheet[y*N:(y+1)*N, x*N:(x+1)*N] = frame(source, i)
    dest.mkdir(parents=True, exist_ok=False)
    path = dest/'wreck_low.png'
    png(path, sheet)
    main, = [e for e in reference['effects'] if e['texture'] == name]
    second = dict(main, texture=path.name, name=path.stem, duration_s=1.925)
    release = dict(effects=[main, second], sha256={name: reference['sha256'][name], path.name: digest(path)})
    (dest/'deck.json').write_text(json.dumps(release, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    export(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
