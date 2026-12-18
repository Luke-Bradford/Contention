"""Directional tank blast. The existing Lift shader, volume layout and shot clock stay fixed."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from column_bake import sample, smooth
from mg_output import release
from muzzle_bake import DX, DUST, N, SECONDS, age, atlas, block, encode, grid

ORIGINAL = Path(__file__).with_name('muzzle_release.json')


def field():
    return np.random.default_rng(1081).standard_normal((48, 48, 48), dtype='f')


def dust(t, noise):
    if not np.isfinite(t) or not 0. <= t <= SECONDS[0]:
        raise ValueError('Invalid dust age')
    if t <= .012 or t == SECONDS[0]:
        return np.zeros(DUST, 'f')
    x, y, z = grid(DUST)
    x, y, z = x-9., y-12., z-DX
    r = np.maximum(.001, np.hypot(x, y))
    u, v = x/r, y/r
    forward = smooth((u-.08)/.84)
    dt = t-.012
    hit = 1.-np.exp(-6.6*dt)
    rise = 1.-np.exp(-5.9*dt)
    spread = 1.-np.exp(-1.6*dt)
    radius = 5.85*hit+.88*(1.-np.exp(-dt*.94))

    def gust(a, b, c):
        return sample(noise, a, b, c, wrap=True).astype('f')

    # The front runs furthest along the barrel. Distinct shoulders fan
    # sideways. The near side stays broken where the hull shelters it.
    angle = np.arctan2(y, x)
    sector = gust(3.4*u+12., 3.4*v+5., 1.3+.15*t)
    rake = gust(10.2*u+7., 10.2*v+3., 4.+.18*t)
    finger = gust(21.*u, 21.*v, 7.+.12*t)
    fan = .982+.405*u-.121*u*u+.033*v-.042*np.cos(5.*angle+.42)
    fan = np.clip(fan+.062*sector+.056*rake+.021*finger, .42, 1.49)
    head = radius*fan
    bed = gust(.88*x, .88*y, 2.2)
    # Inward curl at the crest. Advect the fine eddies separately from
    # stationary bed roughness so the swept lines break up as they rise.
    travelled = (.58*radius+.30*dt)*fan
    a, b = x-u*travelled, y-v*travelled
    roll = gust(.87*a, .87*b, 1.53*z-1.43*t)
    tuft = gust(1.82*a+.46*roll, 1.82*b-.31*roll, 2.8*z-2.2*t)
    grain = gust(3.7*a-.17*tuft, 3.7*b+.19*tuft, 4.1*z-2.63*t)
    strength = np.clip(1.+.27*sector+.41*rake+.23*finger, .14, 1.72)
    head = head + hit*(.14*bed+.18*roll+.085*tuft)
    d = head-r
    width = .245+.415*hit+.68*spread
    # First skirt of heavy dirt runs low and thin. Ripples in the bed
    # feed narrow radial streaks that disperse as the front slows.
    foot = np.exp(-.5*(d/width)**2)*np.exp(-1.55*(z/(.16+.24*rise))**2)
    streak = smooth((d+.18)/(.42+spread))*smooth((r-.2)/(.52+.41*head))
    streak = streak * np.exp(-1.8*(z/(.19+.25*rise))**2)
    streaks = np.clip(.54+.38*rake+.37*finger+.23*bed, 0., 1.55)**1.7
    skirt = (1.12*foot+.71*streak*streaks)*(1.024-.38*forward)

    # Lighter soil rolls over the decelerating front. The high, torn
    # edge travels back over the low layer as the entrained air slows.
    loft = .17+rise*(.201+.678*forward)
    height = np.clip(loft*(.98+.27*sector+.19*rake+.17*roll+.11*tuft), .14, 1.125)*(1.-.18*smooth((t-.75)/1.6))
    q = z/height
    crest = d-(.20+.49*spread+.55*forward)+.37*hit-1.02*hit*(q-.49)**2
    fold = np.exp(-.5*(crest/(width*(.73+.25*spread)))**2)
    rollup = fold*np.exp(-3.02*(q-.665)**2)*(.50+.74*forward)*strength
    # A few long spurs break ahead of the pressure skirt. Keep the core
    # open around the muzzle and the thin late haze low over the tracks.
    tips = np.clip(.29+.44*rake+.34*finger+.19*sector, 0., 1.5)
    tip = np.exp(-.5*((d+.82*hit-.35*q)/(.36+.28*spread))**2)
    tip *= np.exp(-3.9*(q-.48)**2)*tips*forward*(1.-.79*spread)
    haze = .14*spread*spread*smooth((d-.14)/2.)*np.exp(-2.4*(z/.62)**2)
    fleck = np.clip(.92+.28*bed+.43*roll+.29*tuft+.24*grain, .01, 1.96)
    cover = (.38+.62*smooth((r-.21)/1.35))*smooth(r/(.28+.18*radius))
    weight = (.60+.20*u)*smooth(dt/.061)*np.exp(-dt*.734)
    weight *= 1.-smooth((t-1.75)/1.5)
    tears = .14+1.06*smooth((.76+.46*sector+.68*rake+.44*finger+.24*roll)/1.27)
    density = (skirt+rollup+.76*tip+haze)*fleck**1.34*cover*weight*tears
    # Compress the high tail before quantisation to keep light through the fastest jets.
    density = density/(.72+1.28*density)
    # Keep space for the engine's mirrored, sheared and wind-shifted samples.
    density *= 1.-smooth((np.hypot(x-2., y)-8.52)/1.73)
    return density.astype('f')


def inputs(original):
    pins = json.loads(ORIGINAL.read_bytes())['sha256']
    sources = {}
    for name in ('bore.json', 'T_Jet.png', 'T_Bed.png'):
        raw = (original/name).read_bytes()
        if sha256(raw).hexdigest() != pins[name]:
            raise ValueError('Changed Bore source '+name)
        sources[name] = raw
    return sources


def bake(original, dest):
    sources = inputs(original)
    records = json.loads(sources.pop('bore.json'))
    noise = field()
    volume = np.empty(tuple(4*n for n in DUST)+(4,), 'u1')
    for i in range(N):
        volume[block(i, DUST)] = encode(dust(age(i, True), noise))
    with release(dest) as out:
        for name, raw in sources.items():
            (out/name).write_bytes(raw)
        path = out/'T_Lift.png'
        Image.fromarray(atlas(volume)).save(path)
        records['Lift']['sha256'] = sha256(path.read_bytes()).hexdigest()
        (out/'bore.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    bake(Path(sys.argv[1]), Path(sys.argv[2]))
