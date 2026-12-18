"""Original dry mono cues. One voice at pane loss and one at the first landing."""
from pathlib import Path
import sys
import wave

import numpy as np

RATE = 48000


def sound(seed, landing):
    rng = np.random.default_rng(seed)
    y = np.zeros(round(RATE*(.52 if landing else .31)))

    def strike(at, pitch, gain, decay, grit):
        offset = round(at*RATE)
        if not 0 <= offset < len(y):
            raise ValueError('Strike outside the clip')
        t = np.arange(min(len(y)-offset, int(7*decay*RATE)))/RATE
        # Unequal mode spacing and quicker damping of the high partials.
        p = pitch*np.array([1., rng.uniform(1.41, 1.88), rng.uniform(2.28, 3.62)])
        rings = sum(np.sin(2*np.pi*f*t)*np.exp(-t*(1+.65*i)/decay)/(1+i)
                    for i, f in enumerate(p) if f < 16000)
        noise = rng.standard_normal(len(t)+1)
        attack = np.diff(noise)*grit*np.exp(-t/(.13*decay))
        y[offset:offset+len(t)] += gain*(rings+attack)*(1.-np.exp(-t*17000))

    if not landing:
        # Short frame knock, then a rapidly branching crack.
        strike(0., rng.uniform(280, 390), .85, .028, .48)
        strike(.0007, rng.uniform(850, 1450), .57, .019, .69)
    for i in range(32):
        at = 0. if not i else rng.random()**1.6*(.26 if landing else .066)
        pitch = rng.uniform(1550, 6500)
        gain = rng.uniform(.13, .46)*np.exp(-at*4.)
        strike(at, pitch, gain, rng.uniform(.006, .025), .28)
        if landing and i%2:
            strike(at+rng.uniform(.07, .18), pitch, .32*gain, .009, .14)
    y[-960:] *= np.linspace(1., 0., 960)
    peak = .25 if landing else .63
    return np.rint(y*(32767*peak/np.max(np.abs(y)))).astype('<i2')


def bake(folder):
    for landing, cue in enumerate(('crack', 'scatter')):
        for i in range(3):
            pcm = sound(916+i+10*landing, landing)
            with (folder/f'{cue}_{i}.wav').open('xb') as stream, wave.open(stream, 'wb') as wav:
                wav.setparams((1, 2, RATE, 0, 'NONE', ''))
                wav.writeframes(pcm.tobytes())


if __name__ == '__main__':
    bake(Path(sys.argv[1]))
