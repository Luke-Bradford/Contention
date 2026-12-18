"""Offline foley edit. The five original CC0 preview files stay in the #802 cache."""
from hashlib import sha256
import json
from pathlib import Path
import wave

import numpy as np

from mg_output import release

RATE = 48000
METAL = '556648'
ROAD = '719405'
GRIT = '569746'
# Input peak neighbourhoods, seconds. Different metal drops in every cut.
HITS = {
    'pavement': ((.324, 1.44, 2.576), (4.22, 5.58, 6.958)),
    'earth': ((8.96, 10.47, 11.72), (13.02, 14.24, 16.07)),
}
BASE = {
    'pavement': ((ROAD, .227), (ROAD, 1.244), (ROAD, 2.347)),
    'earth': (('319222', .289), ('319222', .846), ('319229', .336)),
}


def sources(cache):
    import soundfile as sf
    pins = json.loads(Path(__file__).with_name('clatter_sources.json').read_bytes())
    audio = {}
    for key in (METAL, ROAD, GRIT, '319222', '319229'):
        path = Path(cache)/(key+'.mp3')
        record = pins[key]
        if record['licence'] != 'CC0-1.0' or sha256(path.read_bytes()).hexdigest() != record['mp3_sha256']:
            raise ValueError('Unexpected source '+key)
        x, sr = sf.read(path, always_2d=True)
        if sr != RATE or not np.isfinite(x).all():
            raise ValueError('Unexpected audio '+key)
        audio[key] = x.mean(axis=1)
    return audio


def cut(samples, time, rate, length, average):
    # Keep a two millisecond lead into the transient and preserve the recorded tail.
    a, b = (round((time+dt)*RATE) for dt in (-.018, .018))
    peak = a+np.argmax(np.abs(samples[a:b]))
    t = np.arange(round(length*RATE))/RATE
    cursor = peak+(t-.002)*(RATE*rate)
    if cursor[0] < 0 or cursor[-1] >= len(samples)-1:
        raise ValueError('Short recording')
    i = cursor.astype(int)
    v = samples[i]+(samples[i+1]-samples[i])*(cursor-i)
    if average > 1:
        v = np.convolve(v, np.ones(average)/average, mode='same')
    v *= np.minimum(1., t/.00055)
    v *= .5-.5*np.cos(np.pi*np.minimum(1., (t[-1]-t)/(.42*length)))
    mag = np.max(np.abs(v))
    if not mag > 1.e-5:
        raise ValueError('Silent source')
    return v/mag


def mix(audio, bed, second, take):
    soil = bed=='earth'
    duration = (.245 if soil else .28) if second else (.415 if soil else .505)
    key, t = BASE[bed][take]
    rate = (.78 if second else .61)+(.04, -.02, .01)[take]
    body = cut(audio[METAL], HITS[bed][int(second)][take], rate, duration, 6 if soil else 2)
    body *= .62 if soil else 1.
    thud = cut(audio[key], t, rate+.09, .155, 8 if soil else 3)
    body[:len(thud)] += thud*(1. if soil else .72)
    offset = round(RATE*(.012+.005*take))
    debris = cut(audio[GRIT], (.307, 1.474, 2.473)[take], rate+.16, .194, 3)
    body[offset:offset+len(debris)] += debris*(.29 if soil else .09)
    if soil:
        # Keep the small stones from reading as another bright metal strike.
        kernel = np.hanning(21)
        body = np.convolve(body, kernel/kernel.sum(), mode='same')
        body[:48] *= np.linspace(0., 1., 48)
        body[-48:] *= np.linspace(1., 0., 48)
    # Match the initial RMS across takes, retaining headroom for the hardest peaks.
    # Sequence::contact owns relative gains and pitch at playback.
    rms = np.sqrt(np.mean(body[:RATE//10]**2))
    gain = min(3000./rms, 23000./np.max(np.abs(body)))
    return np.rint(body*gain).astype('<i2')


def bake(cache, out):
    audio = sources(cache)
    with release(Path(out)) as folder:
        for bed in HITS:
            for second, role in enumerate(('strike', 'rebound')):
                for take in range(3):
                    pcm = mix(audio, bed, second, take)
                    name = f'panel_{bed}_{role}_{take}.wav'
                    with wave.open(str(folder/name), 'wb') as f:
                        f.setparams((1, 2, RATE, len(pcm), 'NONE', ''))
                        f.writeframes(pcm.tobytes())
