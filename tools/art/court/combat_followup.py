"""Supplementary Battle flipbooks. Offline CPU volume projection and optical sprites."""
import hashlib
import json
from pathlib import Path

import numpy as np

from combat_atlas import N, X, Y, bilinear, png, project, smooth, turbulence

ROOT = Path(__file__).resolve().parents[3]/'Saved/Court/Combat/Followup'
# Art playback seconds, seed, tint. No simulation timings or event selection.
CUES = {
    'flash_rifle': (.10, 25, (1, .42, .09)),
    'flash_mg': (.09, 73, (1, .52, .13)),
    'flash_tank': (.24, 54, (1, .35, .06)),
    'puff_dirt': (.59, 78, (.55, .416, .29)),
    'puff_dust': (.66, 93, (.89, .76, .56)),
    'puff_brick': (.64, 15, (.76, .42, .27)),
    'puff_wood': (.56, 27, (.76, .62, .41)),
    'puff_metal': (.38, 43, (.55, .60, .66)),
    'cookoff_jet': (.68, 124, (1, .26, .036)),
    'oil_column': (5., 57, (.118, .109, .104)),
    'collapse_dust': (3.8, 466, (.73, .666, .56)),
    'building_fire': (2.5, 51, (1, .21, .032)),
    'building_smoke': (5., 86, (.38, .35, .32)),
}
SMOKE = {'oil_column', 'building_smoke'}
LOOPS = SMOKE | {'building_fire'}
RES = 64
EDGE = smooth(3, 14, np.minimum.reduce((X, Y, N-1-X, N-1-Y)))


def emissive(name):
    return name.startswith('flash_') or name in ('cookoff_jet', 'building_fire')


def volume(name, phase, rng):
    """Accumulate expanding lobes in xyz before computing six light responses."""
    smoke = name in SMOKE
    collapse = name == 'collapse_dust'
    grid = np.zeros((RES,)*3, 'f')
    for _ in range(68 if smoke else 48):
        angle, speed, up, size, delay = rng.uniform(size=5)
        a = angle*np.pi*2
        age = (phase+delay) % 1 if smoke else max(0, phase-delay*.16)
        if age == 0:
            continue
        if smoke:
            radius = (.032+.115*age)*(.6+size*.58)
            spread = (.045+age*.095)*speed
            z = age*.81
            drift = .117*age**2
            strength = (1-smooth(.73, 1, age))*smooth(0, .07, age)
        else:
            extent = 1-(1-age)**3
            radius = (.017+.12*extent)*(.55+size)
            spread = speed*extent*(.48 if collapse else .30)
            z = (.053+up*(.32 if collapse else .71))*extent
            drift = .04*age
            strength = smooth(0, .11, age)*(1-smooth(.27, 1, age))
        if name.startswith('puff_'):
            # Fit the whole plume in the projection domain, including late lobes.
            spread *= .66
            radius *= .65
            z *= .75
            if name == 'puff_dust':
                strength *= .65
        centre = np.array([.5+drift+spread*np.cos(a), .5+spread*np.sin(a), z])*RES
        width = RES*radius
        low = np.maximum(0, (centre-2.4*width).astype(int))
        high = np.minimum(RES, (centre+2.4*width+1).astype(int))
        sl = tuple(slice(l, h) for l, h in zip(low, high))
        axes = [((np.arange(l, h)-v)/width)**2 for l, h, v in zip(low, high, centre)]
        grid[sl] += strength*np.exp(-axes[0][:, None, None]-axes[1][None, :, None]-axes[2])
    return project(grid, None, (.17 if name == 'oil_column' else .087))


def flare(name, phase, rng, p, q, f):
    loop = name == 'building_fire'
    jet = name == 'cookoff_jet'
    count = 15 if loop else 9
    h = (246-Y)/N
    x = (X-128)/N
    field = np.zeros_like(X)
    if name.startswith('flash_'):
        # Vector star with a hot spine. A short luminous impulse distinct from fire.
        width, reach, rays = {'flash_rifle': (.046, .71, 5), 'flash_mg': (.058, .6, 7),
                              'flash_tank': (.133, .73, 11)}[name]
        length = reach*(.24+.76*smooth(0, .16, phase))*(1-.52*phase)
        u, v = x+.014*p, h+.016*q
        field = 7*np.exp(-(u/width)**2-((v-.27*length)/(.45*length))**2)
        for a in np.linspace(-1.04, 1.04, rays):
            slope = a+rng.uniform(-.12, .12)
            tail = rng.uniform(.42, 1.09)*length/(1+abs(slope))
            field += np.exp(-((u-v*slope)/(.012+width*.18))**2-(v/tail)**4)*3
        return field*(1-smooth(.15, .91, phase))*smooth(-.027, .018, h)*np.clip(1+.39*f, 0, 2)
    for i in range(count):
        a, b, c, d = rng.random(4)
        life = (phase+a) % 1 if loop else phase
        reach = (.41+.5*b)*(1 if loop else smooth(-.09, .21, life))
        lean = (c-.5)*(.32 if jet else .53)
        width = (.034+.068*d)*(.62 if jet else 1)
        offset = (a-.5)*.51 if loop else 0
        u = x-offset-h*lean+.035*p+.08*h*q
        v = h+.035*q
        if loop:
            v -= life*.47
        glow = np.exp(-(u/width)**2-((v-.22*reach)/(.46*reach))**2)
        field += glow*(np.sin(np.pi*life)**2 if loop else 1)
    if loop:
        # Turbulence modulates a continuous hot core. Thresholding signed
        # lattice noise here punched rectangular black cells through the fire.
        core = .72*np.exp(-((x+.024*p)/.186)**4-((h-.13)/.18)**2)
        intensity = np.exp(.62*np.tanh(f+.42*q))
        return (field+core)*intensity*smooth(-.035, .022, h)
    heat = np.maximum(0, field*(.88+.63*f+.35*q)-.055)*smooth(-.035, .022, h)
    heat *= 1-smooth(.19 if jet else .1, 1, phase)
    return heat


def shards(name, t, rng, colour, opacity):
    metal = name == 'puff_metal'
    for _ in range(26 if metal else 16):
        dx, rise, delay, size = rng.random(4)
        life = max(0, t-delay*.13)
        run = (dx-.5)*238
        h = 70+rise*295
        x, y = 128+run*life, 246-h*life+231*life*life
        if y >= 246 or not 0 < x < 255:
            continue
        sl = np.s_[max(0, int(y)-12):int(y)+13, max(0, int(x)-12):int(x)+13]
        u, v = X[sl]-x, Y[sl]-y
        theta = np.arctan2(-h+462*life, run)
        r = u*np.cos(theta)+v*np.sin(theta)
        s = v*np.cos(theta)-u*np.sin(theta)
        length = 4.9 if metal else 2.9 if name == 'puff_wood' else 1.56
        a = np.exp(-(r/length)**2-(s/(.53+size))**2)*(1-smooth(.32, .83, t))
        tint = (1, .84, .48) if metal else np.array(CUES[name][2])*(.43+.57*size)
        old = opacity[sl]*(1-a)
        opacity[sl] = old+a
        colour[sl] = (colour[sl]*old[..., None]+tint*a[..., None])/np.maximum(opacity[sl][..., None], 1e-6)


def frame(name, index):
    _, seed, tint = CUES[name]
    rng = np.random.default_rng(seed)
    t = index/(64 if name in LOOPS else 63)
    p, q, f = turbulence(t, seed)
    if name == 'building_fire':
        # Both samples travel up the tile. Negative phases would clamp
        # the upper rows of the lattice, stretching cells into stripes.
        k = smooth(.04, .84, t)
        p, q, f = k*np.stack((p, q, f))+(1-k)*turbulence(t+1, seed)
    elif name in LOOPS:
        # Same moving noise at both ends, with the phase shifted by one turn.
        k = smooth(.32, .96, t)
        p, q, f = (1-k)*np.stack((p, q, f))+k*turbulence(t-1, seed)
    if emissive(name):
        heat = flare(name, t, rng, p, q, f)
        a = 1-np.exp(-3*heat)
        layers = {'': 1-np.exp(-heat[..., None]*np.array(tint)*2.36)}
    else:
        data = volume(name, t, rng)
        raw = bilinear(data, (X+6*p)*RES/N, (246-Y+5*q)*RES/N)
        a = np.clip(raw[..., 0]*(1+.35*f), 0, 1)*smooth(249, 242, Y)
        light = np.clip(raw[..., 1:]*(1+.17*f[..., None]), 0, 1)
        colour = (.36+.62*light[..., 2]+.22*light[..., 1]+.21*f)[..., None]*np.array(tint)
        layers = {'': colour}
        if name in SMOKE:
            layers.update(_rlt=light[..., :3], _bbf=light[..., 3:])
        else:
            if name.startswith('puff_'):
                if name == 'puff_metal':
                    a *= .36
                shards(name, t, rng, colour, a)
                # Feather the low density tails around the plume, including
                # loose fragments at contact. Leave room for mip filtering.
                r = np.hypot((X-128)/115, (246-Y)/232)
                a *= smooth(1, .74, r+.034*np.tanh(f))*smooth(247, 233, Y)
            a *= 1-smooth(.68, 1, t)
    # Feather the tops of the columns before the texture gutter.
    if name in LOOPS:
        a *= smooth(6, 76 if name in SMOKE else 43, Y+9*f)
        a *= smooth(3, 34, np.minimum(X, N-1-X))
    return {s: np.rint(255*np.clip(np.dstack((rgb, a*EDGE)), 0, 1)).astype('uint8')
            for s, rgb in layers.items()}


def publish(path, writer):
    temp = path.with_suffix('.tmp')
    try:
        writer(temp)
        digest = hashlib.sha256(temp.read_bytes()).hexdigest()
        temp.replace(path)
        return digest
    finally:
        temp.unlink(missing_ok=True)


def export(folder):
    export_pack(folder, 'followup.json', CUES, LOOPS, emissive, frame)


def export_pack(folder, filename, cues, loops, is_emissive, render, decal=None):
    html = player(cues)
    textures = folder/'Textures'
    textures.mkdir(parents=True, exist_ok=True)
    records, hashes = [], {}
    for name, (seconds, _, _) in cues.items():
        sheets = {}
        for i in range(64):
            y, x = divmod(i, 8)
            for suffix, tile in render(name, i).items():
                if suffix not in sheets:
                    sheets[suffix] = np.empty((8*N, 8*N, 4), 'uint8')
                sheets[suffix][y*N:(y+1)*N, x*N:(x+1)*N] = tile
        for suffix, sheet in sheets.items():
            path = textures/(name+suffix+'.png')
            hashes[path.name] = publish(path, lambda temp, pixels=sheet: png(temp, pixels))
        records.append(dict(name=name, duration_s=seconds, loop=name in loops, frames=64,
                            grid=[8, 8], tile_px=N, pivot_uv=[.5, 246/N], alpha='straight',
                            order='row-major top left', colour='linear emissive' if is_emissive(name) else 'sRGB',
                            data_linear=[name+s+'.png' for s in sheets if s], texture=name+'.png'))
        print(name, flush=True)
    pack = dict(effects=records)
    if decal is not None:
        label, pixels = decal
        hashes[label] = publish(textures/label, lambda temp: png(temp, pixels))
        pack['decal'] = dict(texture=label, size_px=list(pixels.shape[:2]), colour='sRGB',
                             alpha='straight', pivot_uv=[.5, .5])
    pack['sha256'] = hashes
    doc = json.dumps(pack, indent=2)+'\n'
    publish(folder/'index.html', lambda temp: temp.write_text(html, encoding='utf-8'))
    publish(folder/filename, lambda temp: temp.write_text(doc, encoding='utf-8'))


def player(cues=None):
    if cues is None:
        cues = CUES
    template = Path(__file__).with_name('combat_preview.html').read_text(encoding='utf-8')
    for token in ('const shots =', 'let running=', 'for(const [key,label]', 'const views=', 'Import/Textures/'):
        if template.count(token) != 1:
            raise ValueError(f'Update the follow-up player for changed combat_preview.html marker {token!r}')
    start, end = template.index('const shots ='), template.index('let running=')
    labels = [[k, k.replace('_', ' ').title(), v[0]] for k, v in cues.items()]
    page = template[:start]+'const shots = '+json.dumps(labels)+'\n'+template[end:]
    page = page[:page.index('for(const [key,label]')] + page[page.index('const views='):]
    page = page.replace('Import/Textures/', 'Textures/').replace('Blender CPU volumes', 'CPU study')
    return page


if __name__ == '__main__':
    export(ROOT)
