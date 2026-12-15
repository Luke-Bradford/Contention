"""Offline game art for the wreck presenter. No event logic or engine imports."""
from pathlib import Path
import numpy as np

from combat_atlas import X, Y, bilinear, smooth, turbulence
from combat_followup import export_pack

ROOT = Path(__file__).resolve().parents[3]/'Saved/Court/Combat/Kills'
CUES = {
    'penetration': (.15, 312, (1., .55, .15)),
    'smoulder_loop': (6.5, 781, (.49, .45, .403)),
    'interior_glow': (1.75, 987, (1., .19, .021)),
}
LOOPS = {'smoulder_loop', 'interior_glow'}
U, H = X-128, 246-Y
TAU = 2*np.pi


def burst(t, rng):
    # Short white pinflash with thin streaks and slower cooling flecks.
    field = np.exp(-((U/22)**2+((H-9)/32)**2))*9*(1-smooth(.015, .28, t))
    for i in range(51):
        angle = rng.uniform(-1.26, 1.26)
        dx, dy = np.sin(angle), np.cos(angle)
        reach = rng.uniform(65, 205)/(1+abs(dx))
        age = np.clip((t-rng.uniform(-.09, .07))/rng.uniform(.44, .98), 0, 1)
        distance = reach*age**.65
        width = rng.uniform(.47, 1.35)
        tail = (22 if i%3 else 5)*(1-.9*age)
        along = U*dx+H*dy-distance
        cross = U*dy-H*dx
        field += 5*np.exp(-(along/tail)**2-(cross/width)**2)*(1-smooth(.27, 1, age))
    return field


def drifting_noise(t, seed):
    # Two rising samples meeting exactly across the loop.
    blend = smooth(.03, .77, t)
    return blend*turbulence(t, seed)+(1-blend)*turbulence(1+t, seed)


def frame(name, index, cues=CUES):
    _, seed, tint = cues[name]
    rng = np.random.default_rng(seed)
    t = index/(64 if name in LOOPS else 63)
    if name == 'interior_glow':
        # Start during a slower part of the pulse for a quiet wrap.
        t = (t+4/64) % 1
    if name == 'smoulder_loop':
        p, q, f = drifting_noise(t, seed)
        z = H/230
        bend = 17*np.sin(7*z-TAU*t)+42*z*z
        field = np.zeros_like(X)
        for offset, scale, phase in rng.random((16, 3)):
            life = (t+phase) % 1
            u = U-bend-(offset-.5)*42+9*p+4*f
            v = H-211*life+10*q
            width = 4+life*19+scale*6
            field += np.exp(-(u/width)**2-(v/(21+life*17))**2)*(
                smooth(0, .09, life)*smooth(1, .49, life))
        a = 1-np.exp(-.22*field*np.exp(.42*np.tanh(f)))
        rgb = (1+.1*f+.2*z)[..., None]*tint
    else:
        if name == 'penetration':
            field = burst(t, rng)
        else:
            p, q, f = drifting_noise(t, seed)
            wave = TAU*t
            flicker = .88+.22*np.sin(3*wave)+.1*np.cos(7*wave)+.07*np.sin(11*wave)
            u, v = U+4*p, H+3*q
            core = np.exp(-(u/43)**4-((v-16)/(17*flicker))**2)
            halo = np.exp(-(u/56)**2-((v-12)/55)**2)
            field = flicker*(2.2*core+.55*halo)*np.exp(.25*np.tanh(f))
        a = 1-np.exp(-field*2.5)
        # Straight alpha. Avoid a dark fringe around hot streaks.
        rgb = (1-np.exp(-field[..., None]*tint))/np.maximum(a[..., None], 1e-6)
    a *= smooth(247, 236, Y)*smooth(10, 52, Y)*smooth(116, 85, abs(U))
    return {'': np.rint(255*np.clip(np.dstack((rgb, a)), 0, 1)).astype('uint8')}


def scorch():
    y, x = np.indices((1024, 1024), np.float32)/1024
    rng = np.random.default_rng(901)
    soot = np.zeros_like(x)
    for n, strength in [(7, .44), (17, .31), (49, .18), (155, .12), (530, .1)]:
        soot += strength*bilinear(rng.normal(size=(n+2, n+2)), x*n, y*n)
    radius = np.hypot((x-.5)*2.92, (y-.5)*2.33)
    fade = smooth(1.04, .74, radius+.21*soot)
    a = .88*fade*smooth(1.12, .86, radius)*np.clip(.92+.13*soot, 0, 1)
    c = np.clip(.081+.067*soot+.086*radius, .029, .29)
    return np.rint(255*np.dstack((c, .82*c, .67*c, a))).astype('uint8')


def export(folder):
    export_pack(folder, 'kills.json', CUES, LOOPS, lambda key: key != 'smoulder_loop',
                lambda key, i: frame(key, i, CUES), decal=('wreck_scorch.png', scorch()))


if __name__ == '__main__':
    export(ROOT)
