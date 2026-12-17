"""Three-round audio edits from the existing #353 CC0 MG recording, preserving the distance layers."""
import hashlib
import io
import json
from pathlib import Path
import sys
import wave

import numpy as np

from mg_output import release

RATE = 44100
GAP_MS = 70
LAYERS = ('close', 'mid', 'far', 'distant')
# Hash the ordered binary digests of the eight original WAVs before using sample offsets.
INPUTS = 'a9c53b17a38c74cccb0f20c345fe99a9ef1b01c84be958fe84ffb773d54c1eae'
# Recording, onset in ms. Use three different attacks and one uninterrupted room tail per edit.
CUTS = (((0, 17), (0, 91), (1, 121)),
        ((0, 165), (1, 48), (0, 375)),
        ((0, 238), (0, 310), (0, 375)))


def sample(ms):
    return round(ms*RATE/1000)


def mix(source, cuts):
    # Move between recordings just before each attack, through four ms of room sound.
    out = np.zeros(sample(820))
    for i, (which, onset) in enumerate(cuts):
        begin = sample(i*GAP_MS)-sample(5) if i else 0
        end = sample((i+1)*GAP_MS)-sample(5)+sample(4) if i < len(cuts)-1 else len(out)
        offset = sample(onset)-sample(4)-(sample(5) if i else 0)
        take = source[which][offset:offset+end-begin]
        if offset < 0 or len(take) != end-begin:
            raise ValueError('Truncated recording')
        gain = np.ones(len(take))
        gain[:sample(4)] = np.sin(np.linspace(0, np.pi/2, sample(4)))**2
        out[begin:end] += (take-out[begin:end])*gain
    out[-sample(150):] *= np.cos(np.linspace(0, np.pi/2, sample(150)))**2
    out[-1] = 0.
    return out


def measure(samples):
    """Time of strongest four-ms RMS transient near each expected attack, before propagation."""
    if len(samples) != sample(820) or not np.isfinite(samples).all() or not samples.any():
        raise ValueError('Empty, invalid or truncated edit')
    window = sample(4)
    energy = np.r_[0., np.cumsum(samples**2)]
    envelope = np.sqrt(np.maximum(0., (energy[window:]-energy[:-window])/window))
    peaks = []
    for n in range(3):
        lo = sample(n*GAP_MS)
        hi = lo+sample(20)
        peaks.append(lo+int(envelope[lo:hi].argmax()))
    if np.abs(samples).max() >= 1:
        raise ValueError('Clipped edit')
    if samples[0] or samples[-1]:
        raise ValueError('Nonzero edit boundary')
    if min(envelope[peaks]) < .35*envelope.max():
        raise ValueError('Lost transient')
    if envelope[sample(320):].max() > .3*envelope.max():
        raise ValueError('Loud tail')
    return [round(1000*(p+window/2)/RATE, 2) for p in peaks]


def read(raw):
    with wave.open(io.BytesIO(raw)) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, RATE):
            raise ValueError('Expected mono 16-bit 44.1 kHz')
        return np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float)/32768


def run(source, output):
    files = {(layer, i): (source/layer/'single'/f'mg_{layer}_{i}.wav').read_bytes()
             for layer in LAYERS for i in range(2)}
    digest = hashlib.sha256(b''.join(hashlib.sha256(v).digest() for v in files.values())).hexdigest()
    if digest != INPUTS:
        raise ValueError('MG audio inputs changed')
    with release(output) as stage:
        write_edits(files, stage, digest)


def write_edits(files, output, digest):
    rows = {}
    for layer in LAYERS:
        tracks = [read(files[layer, i]) for i in range(2)]
        for i, cuts in enumerate(CUTS):
            path = output/layer/'single'/f'mg_{layer}_{i}.wav'
            path.parent.mkdir(exist_ok=True, parents=True)
            x = mix(tracks, cuts)
            measure(x)
            with wave.open(str(path), 'wb') as f:
                f.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
                f.writeframes(np.rint(x*32768).astype('<i2').tobytes())
            raw = path.read_bytes()
            rows[path.relative_to(output).as_posix()] = dict(sha256=hashlib.sha256(raw).hexdigest(),
                                                            peaks_ms=measure(read(raw)))
    doc = dict(source='Cymeon 205901', licence='CC0-1.0', source_digest=digest,
               gap_ms=GAP_MS, rate=RATE, files=rows)
    (output/'cuts.json').write_text(json.dumps(doc, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
