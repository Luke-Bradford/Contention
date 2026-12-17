"""One linear RGBA sheet for five MG impulses viewed end-on and across the barrel (#904)."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

from combat_atlas import N, X, Y, png, smooth


FILE = 'mg_burst.png'
SEEDS = (741, 334, 1601, 88, 202)
# Six exposure samples in the existing 70 ms interval between visual rounds.
STEP = .010
FADE = (1., .97, .78, .53, .24, .055)
LAYERS = ('core', 'halo', 'afterglow', 'end_on')
FOOT = (.5, 246/N)
CENTRE = (.5, .5)
EDGE = smooth(6, 15, np.minimum.reduce((X, Y, N-1-X, N-1-Y)))


def eddies(seed):
    """Aperiodic, multiscale gas breakup. Advect the same field down the barrel for the take."""
    rng = np.random.default_rng(seed)
    field = np.zeros((128, 128, 128), 'f')
    for n, amount in ((9, .96), (19, .73), (41, .49), (83, .28)):
        grid = rng.standard_normal((n, n, n), dtype='f')
        p = np.linspace(0, n, 128, endpoint=False, dtype='f')
        lo = p.astype(int)
        w = smooth(0, 1, p-lo).astype('f')
        for _ in range(3):
            grid = np.moveaxis(grid, 0, -1)
            grid = grid[..., lo]*(1-w)+grid[..., (lo+1) % n]*w
        field += amount*grid
    return field


def gas(take, frame, field):
    """A sheared jet and rolling pockets of luminous gas. Axes are forward, up and across."""
    rng = np.random.default_rng(SEEDS[take])
    t = (frame+.5)/len(FADE)
    # Same pocket velocities throughout a take. Keep the nozzle registered.
    q = (np.arange(128, dtype='f')+.5)/128
    x = (FOOT[1]-q)[:, None, None]
    z = (.5-q)[None, :, None]
    y = (q-.5)[None, None, :]
    a, b, reach = rng.uniform(-1., 1., 3)
    length = (.53+.29*(1-np.exp(-5*t)))*(1+.085*reach)
    fx = x/length
    n = np.roll(field, (-6*frame, -frame, frame), axis=(0, 1, 2))
    shear = (.013+.028*t)*smooth(.015, .38, x)
    v = y+shear*n.transpose(0, 2, 1)-.043*fx*a
    w = z+shear*n[:, ::-1, :]-.045*fx*b
    radius = .035+.075*smooth(.025, .27, fx)*(1-smooth(.36, .95, fx))
    r2 = (v*v+w*w)/radius**2
    # Narrow hot core inside a cooler turbulent envelope, then fingers of burning gas.
    light = 8.4*np.exp(-1.65*r2-(fx/.61)**4) + 1.18*np.exp(-.47*r2-(fx/.75)**4)
    for _ in range(10):
        angle, speed, size, spread, strength = rng.uniform(size=5)
        angle *= 2*np.pi
        centre = (.10+.37*spread)*fx*(.77+.40*t)
        rad = .012+.031*size+.018*t
        d = (fx-.31-.21*speed-.12*t)/(.13+.17*speed)
        dv = v-centre*np.cos(angle)
        dw = w-centre*np.sin(angle)
        light += (.61+3.6*strength)*np.exp(-d*d-(dv*dv+dw*dw)/(rad*rad))
    light *= np.maximum(0, .95+.96*n)
    light = np.maximum(light-.072, 0)*smooth(-.007, .04, x)*(1-smooth(.76, .91, x))
    light += 8*np.exp(-((y/.032)**2+(z/.032)**2+((x-.047)/.095)**2))*smooth(-.013, .009, x)
    return light


def pixels(rgb, alpha):
    """Keep straight colour in the margins so filtering does not multiply the edge by black."""
    a = np.clip(alpha*EDGE, 0, 1)
    rgba = np.dstack((np.broadcast_to(rgb, (N, N, 3)), a))
    if not np.isfinite(rgba).all():
        raise ValueError('Invalid radiance')
    return np.rint(np.clip(rgba, 0, 1)*255).astype('u1')


def project(density, axis, frame):
    # Integrate the two views of the same volume before the optical rolloff.
    optical = density.mean(axis=axis)*3.46
    # Bilinear reconstruction of the half-resolution volume projection.
    pos = (np.arange(N, dtype='f')+.5)*len(optical)/N-.5
    i = np.floor(pos).astype(int)
    k = pos-i
    lo, hi = np.clip(i, 0, len(optical)-1), np.clip(i+1, 0, len(optical)-1)
    mix = optical[:, lo]*(1-k)+optical[:, hi]*k
    mass = mix[lo]*(1-k[:, None])+mix[hi]*k[:, None]
    heat = 1-np.exp(-mass*(1.26-.14*frame))
    rgb = np.stack((.88+.12*heat, .20+.63*heat**2, .024+.50*heat**5), axis=2)
    return pixels(rgb, (1-np.exp(-mass))*FADE[frame])


def streak(layer):
    """Neutral masks. The battle supplies faction tint, brightness, length, direction and fade."""
    x = (X+.5)/N-.5
    if layer == 'end_on':
        r = x*x+((Y+.5)/N-.5)**2
        return pixels((1, 1, 1), .71*np.exp(-r/.019)+.29*np.exp(-r/.075))
    width, fall = {'core': (.23, .45), 'halo': (.29, .91), 'afterglow': (.36, 1.61)}[layer]
    # Head at the foot. +V points downrange, toward the hit. Keep energy inside the segment.
    t = (Y+.5)/N
    long = smooth(.03, .23, t)*(1-smooth(.9, .969, t))
    profile = np.exp(-(x/(width*(.41+.59*t)))**2)
    return pixels((1, 1, 1), profile*long*(.08+.92*t**fall))


def layout():
    clips = []
    for take in range(len(SEEDS)):
        for view, pivot in (('side', FOOT), ('front', CENTRE)):
            clips.append(dict(take=take, view=view, start=len(clips)*len(FADE),
                              count=len(FADE), pivot_uv=pivot))
    offset = len(clips)*len(FADE)
    layers = {key: dict(cell=offset+i, pivot_uv=CENTRE if key == 'end_on' else FOOT)
              for i, key in enumerate(LAYERS)}
    if offset+len(layers) != 64:
        raise ValueError('Incomplete layout')
    return dict(texture=FILE, tile_px=N, grid=[8, 8], order='row-major top left', alpha='straight',
                colour='linear emissive', loop=False, frame_s=STEP, duration_s=len(FADE)*STEP,
                clips=clips, streaks=layers)


def render(out):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = layout()
    sheet = np.zeros((8*N, 8*N, 4), 'u1')

    def put(cell, tile):
        row, column = divmod(cell, 8)
        sheet[row*N:(row+1)*N, column*N:(column+1)*N] = tile

    for take, seed in enumerate(SEEDS):
        field = eddies(seed)
        for frame in range(len(FADE)):
            density = gas(take, frame, field)
            for axis, view in enumerate(('front', 'side')):
                clip, = [c for c in doc['clips'] if c['take'] == take and c['view'] == view]
                put(clip['start']+frame, project(density, axis, frame))
    for key, record in doc['streaks'].items():
        put(record['cell'], streak(key))
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/'ready'
        stage.mkdir()
        png(stage/FILE, sheet)
        doc['sha256'] = sha256((stage/FILE).read_bytes()).hexdigest()
        (stage/'burst.json').write_text(json.dumps(doc, indent=2)+'\n', encoding='utf8')
        stage.rename(out)
    print(doc['sha256'], out/FILE)


if __name__ == '__main__':
    render(Path(sys.argv[1]))
