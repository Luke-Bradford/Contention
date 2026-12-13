"""Combat audio prep (#353): cut the CC0 source files into the /Game/Audio layout and synthesise the N-wave cracks.

Offline step before import_353_audio.py (which runs inside the editor). Needs numpy and soundfile
(pip install soundfile numpy; the home line is slow: go through the throttle proxy). Run with -I:
    python -I tools/unreal/audio_prep_353.py <dir with <freesound id>.mp3 files> <out dir>
Output: <out>/<set>/[<layer>/single/]<name>.wav, 16-bit mono, peak 0.7 (the C++ mix sets levels).

The sources are the freesound HQ previews (lossy mp3): the originals need a login. Every file's licence is
CC0 (read on its page, data/audio_sources.json). Layers of a gunshot are cut and filtered from the same few
recordings: a real close/mid/far set needs more material (docs/design/combat-audio.md 12).
"""
import os
import sys

import numpy as np
import soundfile as sf

PEAK = 0.7


def load(src, sid):
    d, sr = sf.read(os.path.join(src, sid + ".mp3"))
    return (d.mean(axis=1) if d.ndim > 1 else d).astype(np.float64), sr


def onset(d, sr):
    """Sample of the first point within 25 % of the file's peak."""
    return int(np.argmax(np.abs(d) >= 0.25 * np.abs(d).max()))


def window(d, sr, start_s, len_s):
    a = max(0, int(start_s * sr))
    return d[a : a + int(len_s * sr)].copy()


def lowpass(d, sr, hz):
    """Zero-phase brick-wall in the FFT domain with a short Hann-shaped skirt (offline, so no ringing concerns)."""
    spec = np.fft.rfft(d)
    f = np.fft.rfftfreq(len(d), 1 / sr)
    spec *= np.clip(1.0 - (f - hz) / (hz * 0.3 + 1e-9), 0.0, 1.0)
    return np.fft.irfft(spec, len(d))


def fade(d, sr, head_s=0.002, tail_s=0.05):
    h, t = int(head_s * sr), int(tail_s * sr)
    d = d.copy()
    if h:
        d[:h] *= np.linspace(0, 1, h)
    if t and len(d) > t:
        d[-t:] *= np.linspace(1, 0, t)
    return d


def loopable(d, sr, xf_s=1.0):
    """Equal-power crossfade of the end into the start: the result loops with no click."""
    n = int(xf_s * sr)
    if len(d) < 2 * n:
        raise ValueError(f"loop source of {len(d) / sr:.1f} s is shorter than two crossfades ({2 * xf_s} s)")
    t = np.linspace(0, np.pi / 2, n)
    head, tail = d[:n] * np.sin(t), d[-n:] * np.cos(t)
    return np.concatenate([head + tail, d[n : len(d) - n]])


def steadiest(d, sr, len_s, lo_s=0.0, hi_s=None):
    """Start of the len_s window with the lowest RMS variation (a loop must not contain a gear change)."""
    hi_s = hi_s if hi_s is not None else len(d) / sr
    if hi_s - lo_s < len_s:
        raise ValueError(f"source has {hi_s - lo_s:.1f} s between {lo_s} s and {hi_s:.1f} s, a {len_s} s loop was asked for")
    best, best_t = 1e9, lo_s
    win = int(len_s * sr)
    for k in range(int((hi_s - lo_s - len_s) * 2) + 1):  # windows every 0.5 s: at least one, as the check above passed
        t = lo_s + k * 0.5
        a = int(t * sr)
        seg = d[a : a + win]
        blocks = len(seg) // (sr // 10)
        rms = np.sqrt(np.mean(seg[: blocks * (sr // 10)].reshape(blocks, sr // 10) ** 2, axis=1))
        cv = rms.std() / (rms.mean() + 1e-9)
        if cv < best:
            best, best_t = cv, t
    return best_t


def save(out, rel, d, sr):
    p = os.path.join(out, rel + ".wav")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    d = d / (np.abs(d).max() + 1e-12) * PEAK
    sf.write(p, d.astype(np.float32), sr, subtype="PCM_16")
    print("wrote", rel, round(len(d) / sr, 2), "s", sr, "Hz")


def n_wave(sr, width_ms, tail_ms, seed):
    """A supersonic crack (combat-audio.md 12.3): a Friedlander-like N (sharp rise, linear fall through zero to a
    negative peak, sharp return), then a short decaying band of noise for the room, high-passed by differencing."""
    rng = np.random.default_rng(seed)
    w = max(4, int(sr * width_ms / 1000))
    n = np.concatenate([np.linspace(1, -1, w), np.zeros(1)])
    n[0] = 1.0
    t = int(sr * tail_ms / 1000)
    out = np.zeros(len(n) + t + int(sr * 0.02))  # 20 ms of silence after the tail
    out[: len(n)] += n
    noise = np.diff(rng.standard_normal(t + 1)) * np.exp(-np.arange(t) / (t / 4.0))
    out[len(n) : len(n) + t] += 0.35 * noise / (np.abs(noise).max() + 1e-12)
    return out


def main(src, out):
    # Rifle: close = the field recording's report and the bolt rifle; mid = the tail of the long recording;
    # far = a hunt in Provence; distant = the field recording of a distant shot.
    d, sr = load(src, "710084")
    o = onset(d, sr)
    save(out, "shot_rifle/close/single/rifle_close_a", fade(window(d, sr, o / sr - 0.01, 1.4), sr), sr)
    save(out, "shot_rifle/mid/single/rifle_mid_a", fade(lowpass(window(d, sr, o / sr + 0.15, 2.5), sr, 5000), sr, 0.05), sr)
    d, sr = load(src, "450852")
    save(out, "shot_rifle/close/single/rifle_close_b", fade(d, sr), sr)
    d, sr = load(src, "842326")
    o = onset(d, sr)
    save(out, "shot_rifle/far/single/rifle_far_a", fade(lowpass(window(d, sr, o / sr - 0.02, 3.5), sr, 4000), sr), sr)
    d, sr = load(src, "85571")
    o = onset(d, sr)
    save(out, "shot_rifle/distant/single/rifle_distant_a", fade(lowpass(window(d, sr, o / sr - 0.05, 5.0), sr, 1500), sr), sr)

    # MG: three bursts from the blank recording, the highest-energy onsets 3 s apart; layers by low-pass.
    d, sr = load(src, "205901")
    env = np.sqrt(np.convolve(d**2, np.ones(sr // 20) / (sr // 20), mode="same"))
    picks = []
    for i in np.argsort(env)[::-1]:
        if all(abs(i - p) > 3 * sr for p in picks):
            picks.append(int(i))
        if len(picks) == 3:
            break
    for k, p in enumerate(sorted(picks)):
        seg = fade(window(d, sr, p / sr - 0.4, 1.8), sr)
        save(out, f"shot_mg/close/single/mg_close_{k}", seg, sr)
        save(out, f"shot_mg/mid/single/mg_mid_{k}", lowpass(seg, sr, 5000), sr)
        save(out, f"shot_mg/far/single/mg_far_{k}", lowpass(seg, sr, 2200), sr)
        save(out, f"shot_mg/distant/single/mg_distant_{k}", lowpass(seg, sr, 800), sr)

    # Tank gun: one salute gun (mp3 source): far layer, and a low-passed copy for distant.
    d, sr = load(src, "252281")
    o = onset(d, sr)
    seg = fade(window(d, sr, o / sr - 0.02, 5.0), sr)
    save(out, "shot_tank_gun/far/single/tank_far_a", seg, sr)
    save(out, "shot_tank_gun/distant/single/tank_distant_a", lowpass(seg, sr, 700), sr)

    # Heavy blast: a 70 t mining blast: mid (cut of the onset), far (low-passed), distant (rumble).
    d, sr = load(src, "475780")
    o = onset(d, sr)
    seg = window(d, sr, o / sr - 0.05, 14.0)
    save(out, "blast_heavy/mid/single/blast_mid_a", fade(lowpass(seg[: 8 * sr], sr, 6000), sr, 0.002, 0.5), sr)
    save(out, "blast_heavy/far/single/blast_far_a", fade(lowpass(seg, sr, 2500), sr, 0.005, 1.0), sr)
    save(out, "blast_heavy/distant/single/blast_distant_a", fade(lowpass(seg, sr, 600), sr, 0.01, 1.5), sr)

    d, sr = load(src, "148827")
    save(out, "impact_stone/ricochet_a", fade(d, sr), sr)

    # Loops (equal-power crossfade of the end into the start).
    for sid, name, len_s, lo, hi in [
        ("329800", "tracks_heavy/loop_a", 10.0, 0.0, None),
        ("121531", "tracks_medium/loop_a", 7.0, 0.0, None),
        ("406885", "engine_wheeled_light/loop_a", 9.0, 2.0, 20.0),
        ("864821", "engine_wheeled_heavy/loop_a", 9.0, 0.0, None),
        ("579557", "amb_wind/loop_a", 24.0, 0.0, None),
        ("553733", "amb_open/loop_a", 24.0, 0.0, None),
        ("567504", "amb_birds/loop_a", 30.0, 0.0, None),
        ("842057", "amb_water/loop_a", 24.0, 0.0, None),
    ]:
        d, sr = load(src, sid)
        t = steadiest(d, sr, len_s, lo, hi)
        seg = d[int(t * sr) : int((t + len_s) * sr)]
        save(out, name, loopable(seg, sr, 1.0), sr)

    # Cracks: N-wave synthesis, three variants each (width, tail and noise seed vary).
    sr = 48000
    for k, (w, tl) in enumerate([(0.25, 6.0), (0.30, 8.0), (0.22, 5.0)]):
        save(out, f"crack_small/crack_small_{k}", n_wave(sr, w, tl, 100 + k), sr)
    for k, (w, tl) in enumerate([(0.70, 18.0), (0.85, 22.0), (0.60, 14.0)]):
        save(out, f"crack_large/crack_large_{k}", n_wave(sr, w, tl, 200 + k), sr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
