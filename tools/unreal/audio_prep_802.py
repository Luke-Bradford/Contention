"""Combat audio prep (#802): the files for the sets #353 left empty, cut from CC0 Freesound previews or synthesised.

Offline step before import_353_audio.py (which runs inside the editor and imports every wav under <out>). Needs numpy and
soundfile. Run:  python tools/unreal/audio_prep_802.py <dir with <freesound id>.mp3 files> <out dir>
Output: <out>/<set>/[<layer>/single/]<name>.wav, 16-bit mono, peak 0.7 (the C++ mix sets levels), same layout as #353.

Sources are the freesound HQ previews (lossy mp3), every one CC0 (page read on 2026-12-13, data/audio_sources.json). The
Sonniss bundles (the first choice of docs/design/combat-audio.md 12.4) sit behind a bot challenge that the script-driven
download cannot pass, so sets that need a recording no CC0 field recording gives are stand-ins, said so in their
manifest notes (launch_missile, launch_mlrs, launch_mortar, blast_small, the impacts and hits, engine_tracked_*). One set
has no honest source and stays empty: shot_autocannon (the only CC0 recording is cut from a news video, rejected by 12.1).
"""
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_prep_353 import fade, loopable, lowpass, onset, save, steadiest, window  # noqa: E402

LAYER_LP = {"close": None, "mid": 5000, "far": 2200, "distant": 800}


def load(src, sid):
    d, sr = sf.read(os.path.join(src, sid + ".mp3"))
    return (d.mean(axis=1) if d.ndim > 1 else d).astype(np.float64), sr


def highpass(d, sr, hz):
    return d - lowpass(d, sr, hz)


def peaks(d, sr, n, gap_s, lo=0.0):
    """Start samples of the n loudest events at least gap_s apart (50 ms RMS envelope), in time order."""
    w = max(1, sr // 20)
    env = np.sqrt(np.convolve(d**2, np.ones(w) / w, mode="same"))
    picks = []
    for i in np.argsort(env)[::-1]:
        if i < lo * sr:
            continue
        if all(abs(int(i) - p) > gap_s * sr for p in picks):
            picks.append(int(i))
        if len(picks) == n:
            break
    return sorted(picks)


def event(d, sr, centre, pre_s, len_s):
    """A len_s window that begins pre_s before the first sample at 25 % of the local peak around `centre`."""
    a = max(0, centre - int(0.3 * sr))
    seg = d[a : centre + int(0.3 * sr)]
    on = a + int(np.argmax(np.abs(seg) >= 0.25 * np.abs(seg).max()))
    return window(d, sr, on / sr - pre_s, len_s)


def layered(out, name, tag, seg, sr, tail=0.05):
    """close = the cut itself, mid/far/distant = the same cut low-passed (the #353 convention)."""
    for layer, hz in LAYER_LP.items():
        s = seg if hz is None else lowpass(seg, sr, hz)
        save(out, f"{name}/{layer}/single/{tag}", fade(s, sr, 0.002, tail), sr)


def speed(d, factor):
    """Play back at `factor` x speed (0.8 = slower and lower), linear resampling."""
    x = np.arange(0, len(d) - 1, factor)
    return np.interp(x, np.arange(len(d)), d)


def loop_of(d, sr, len_s, lo=0.0, hi=None):
    t = steadiest(d, sr, len_s, lo, hi)
    return loopable(d[int(t * sr) : int((t + len_s) * sr)], sr, 1.0)


# ---- synthesis (shaped noise only: docs/design/combat-audio.md 12.4 rule 3) ---------------------------------------------

def bandnoise(rng, sr, n, lo, hi):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / sr)
    spec *= (f >= lo) & (f <= hi)
    x = np.fft.irfft(spec, n)
    return x / (np.abs(x).max() + 1e-12)


def pop(rng, sr, hard=1.0):
    """A dull pop: a thump chirping down from 140 Hz (exp decay 35 ms) and a low-passed noise burst (12 ms)."""
    n = int(sr * 0.25)
    t = np.arange(n) / sr
    thump = np.sin(2 * np.pi * (140 - 400 * t) * t) * np.exp(-t / 0.035)
    burst = bandnoise(rng, sr, n, 80, 2600 * hard) * np.exp(-t / 0.012)
    return 0.8 * thump + 0.7 * burst


def smoke_pop_hiss(sr, seed):
    rng = np.random.default_rng(seed)
    n = int(sr * 7.0)
    t = np.arange(n) / sr
    hiss = bandnoise(rng, sr, n, 1800, 9000)
    # a burning canister: swells for 0.4 s, holds, thins to nothing; slow irregular flutter
    env = np.minimum(1, t / 0.4) * np.exp(-np.maximum(0, t - 3.0) / 1.6)
    flutter = 1 + 0.15 * np.interp(t, np.linspace(0, 7, 40), rng.standard_normal(40))
    out = 0.55 * hiss * env * flutter
    out[: int(sr * 0.25)] += pop(rng, sr)
    return out


def smoke_discharger(sr, seed):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(sr * 1.4))
    t0 = 0.0
    for k in range(5 + seed % 2):
        p = pop(rng, sr, 0.8) * (0.9 ** k)
        a = int(t0 * sr)
        out[a : a + len(p)] += p[: len(out) - a]
        t0 += rng.uniform(0.06, 0.13)
    return out


def smoke_shell(sr, seed):
    rng = np.random.default_rng(seed)
    n = int(sr * 1.2)
    t = np.arange(n) / sr
    crack = bandnoise(rng, sr, n, 150, 1800) * np.exp(-t / 0.02)
    body = bandnoise(rng, sr, n, 60, 400) * np.exp(-t / 0.18)
    return 0.8 * crack + 0.6 * body


def incoming(sr, seed, heavy):
    """A 2 s approach ending at the burst: a narrow whistle that rises in pitch and level (mortar), or a wide falling rush
    with a low rumble (heavy shell / rocket)."""
    rng = np.random.default_rng(seed)
    n = int(sr * 2.0)
    t = np.arange(n) / sr
    u = t / 2.0
    gain = (0.05 + 0.95 * u**2.2) * np.minimum(1, (2.0 - t) / 0.01)
    if heavy:
        w = bandnoise(rng, sr, n, 300, 3500)
        spec = np.fft.rfft(w)
        f = np.fft.rfftfreq(n, 1 / sr)
        x = np.fft.irfft(spec * (1 / (1 + (f / 1400.0) ** 2)), n)
        x = x / (np.abs(x).max() + 1e-12)
        rumble = bandnoise(rng, sr, n, 30, 160) * u
        return gain * (0.8 * x + 0.5 * rumble)
    f0 = 1300 + 900 * u
    phase = 2 * np.pi * np.cumsum(f0) / sr
    tone = np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.15 * bandnoise(rng, sr, n, 1000, 5000)
    return gain * tone * (1 + 0.04 * np.sin(2 * np.pi * 9 * t))


def main(src, out):
    # --- shots ------------------------------------------------------------------------------------------------------
    d, sr = load(src, "249146")  # two runs of a .50 machine gun, medium distance, exterior
    for k, p in enumerate(peaks(d, sr, 3, 3.0)):
        layered(out, "shot_hmg", f"hmg_{k}", fade(event(d, sr, p, 0.05, 1.6), sr), sr, 0.2)
    d, sr = load(src, "668071")  # one .50 BMG round at a range
    o = onset(d, sr)
    layered(out, "shot_hmg", "hmg_3", fade(window(d, sr, o / sr - 0.02, 1.8), sr), sr, 0.3)

    d, sr = load(src, "163458")  # 40 mm launcher, the shot only
    layered(out, "shot_agl", "agl_0", fade(d, sr), sr, 0.05)
    d, sr = load(src, "834235")  # two soldiers, dummy rounds
    for k, p in enumerate(peaks(d, sr, 2, 0.5)):
        layered(out, "shot_agl", f"agl_{k + 1}", fade(event(d, sr, p, 0.03, 0.9), sr), sr, 0.1)

    # --- launches: the RPG recording gives the rocket; missile and MLRS use other cuts of it (stand-ins), the tube and the
    # howitzer use the 100 mm gun recording --------------------------------------------------------------------------
    d, sr = load(src, "249298")
    shots = peaks(d, sr, 3, 2.0)
    for k, p in enumerate(shots):
        seg = fade(event(d, sr, p, 0.05, 3.0), sr)
        layered(out, "launch_rocket", f"rocket_{k}", seg, sr, 0.3)
        layered(out, "launch_missile", f"missile_{k}", lowpass(seg, sr, 6000), sr, 0.3)
        layered(out, "launch_mlrs", f"mlrs_{k}", speed(seg, 0.85), sr, 0.3)
    d, sr = load(src, "252281")
    o = onset(d, sr)
    layered(out, "launch_howitzer", "howitzer_0", fade(window(d, sr, o / sr - 0.02, 6.0), sr), sr, 0.8)
    layered(out, "launch_howitzer", "howitzer_1", speed(fade(window(d, sr, o / sr - 0.02, 6.0), sr), 0.8), sr, 0.8)
    layered(out, "launch_mortar", "mortar_0", fade(lowpass(window(d, sr, o / sr - 0.02, 1.6), sr, 1800), sr), sr, 0.3)
    layered(out, "launch_mortar", "mortar_1", fade(lowpass(speed(window(d, sr, o / sr - 0.02, 1.6), 1.25), sr, 1600), sr), sr, 0.3)

    # --- blasts -----------------------------------------------------------------------------------------------------
    d, sr = load(src, "693421")  # a stun grenade, semi-exterior
    layered(out, "blast_small", "small_0", fade(d, sr), sr, 0.2)
    d, sr = load(src, "251401")  # dynamite on a rock face, high mountain
    o = onset(d, sr)
    layered(out, "blast_medium", "medium_0", fade(window(d, sr, o / sr - 0.03, 4.0), sr), sr, 0.6)
    big = window(d, sr, o / sr - 0.03, 9.0)
    layered(out, "blast_large", "large_0", speed(fade(big, sr), 0.8), sr, 1.0)
    d, sr = load(src, "389303")
    p = peaks(d, sr, 1, 5.0)[0]
    save(out, "blast_debris/debris_0", fade(window(d, sr, p / sr - 0.5, 6.0), sr, 0.05, 0.5), sr)
    d, sr = load(src, "569746")
    save(out, "blast_debris/debris_1", fade(d, sr, 0.01, 0.2), sr)

    # --- smoke and incoming (shaped noise, synthesis allowed) ---------------------------------------------------------------
    sr = 48000
    for k in range(3):
        save(out, f"smoke_pop_hiss/hiss_{k}", fade(smoke_pop_hiss(sr, 300 + k), sr, 0.001, 0.4), sr)
        save(out, f"smoke_discharger/discharger_{k}", fade(smoke_discharger(sr, 310 + k), sr), sr)
        save(out, f"smoke_shell/shell_{k}", fade(smoke_shell(sr, 320 + k), sr), sr)
        save(out, f"incoming_mortar/whistle_{k}", fade(incoming(sr, 330 + k, False), sr, 0.05, 0.005), sr)
        save(out, f"incoming_heavy/rush_{k}", fade(incoming(sr, 340 + k, True), sr, 0.05, 0.005), sr)

    # --- impacts and hits (foley and range recordings; the first file by name plays) ------------------------------------------
    for sid, name, tag, n, gap, ln in [
        ("319222", "impact_soil", "soil_0", 1, 1.0, 1.2),
        ("319229", "impact_soil", "soil_1", 1, 1.0, 1.2),
        ("719405", "impact_asphalt", "asphalt", 3, 0.6, 0.9),
        ("824111", "impact_foliage", "foliage", 3, 1.5, 0.8),
        ("706979", "impact_concrete", "concrete", 3, 1.0, 1.0),
        ("735273", "impact_plaster", "plaster", 3, 1.5, 0.8),
        ("182263", "impact_metal", "metal_a", 3, 1.5, 1.0),
        ("116645", "impact_metal", "metal_b", 3, 1.0, 0.9),
        ("483999", "hit_soft", "soft_a", 1, 1.0, 0.5),
        ("333516", "hit_soft", "soft_b", 3, 1.0, 0.6),
        ("406562", "hit_bounce", "bounce_a", 1, 1.0, 0.8),
        ("556648", "hit_pen", "pen", 3, 2.0, 1.2),
    ]:
        d, sr = load(src, sid)
        for k, p in enumerate(peaks(d, sr, n, gap)):
            save(out, f"{name}/{tag}_{k}", fade(event(d, sr, p, 0.01, ln), sr, 0.001, 0.08), sr)
    d, sr = load(src, "445109")
    save(out, "impact_mud/mud_0", fade(d, sr, 0.001, 0.05), sr)
    d, sr = load(src, "554595")
    save(out, "impact_water/water_0", fade(d, sr, 0.001, 0.05), sr)
    # a clang for a round that glanced off armour: the metal-hit recording again, high-passed so it rings thin and bright
    d, sr = load(src, "182263")
    for k, p in enumerate(peaks(d, sr, 2, 2.0)):
        save(out, f"hit_bounce/bounce_b_{k}", fade(highpass(event(d, sr, p, 0.01, 0.9), sr, 600), sr, 0.001, 0.08), sr)

    # --- loops ------------------------------------------------------------------------------------------------------
    d, sr = load(src, "165199")
    save(out, "engine_tracked_heavy/loop_a", loop_of(d, sr, 12.0), sr)
    d, sr = load(src, "165200")
    save(out, "engine_tracked_medium/loop_a", loop_of(d, sr, 10.0), sr)
    d, sr = load(src, "564436")
    save(out, "amb_forest/loop_a", loop_of(d, sr, 30.0), sr)
    d, sr = load(src, "331442")
    save(out, "amb_village/loop_a", loop_of(d, sr, 30.0), sr)
    # battle bed: distant fireworks (a constant far rumble with louder pops) under a few far shots, low-passed
    d, sr = load(src, "434225")
    bed = lowpass(loop_of(d, sr, 24.0), sr, 2500)
    rng = np.random.default_rng(802)
    for sid, hz in (("842326", 1800), ("85571", 1200)):
        g, gsr = load(src, sid)
        o = onset(g, gsr)
        shot = lowpass(window(g, gsr, o / gsr - 0.02, 3.0), gsr, hz)
        if gsr != sr:
            shot = np.interp(np.arange(0, len(shot), gsr / sr), np.arange(len(shot)), shot)
        shot = shot / (np.abs(shot).max() + 1e-12) * 0.35 * np.abs(bed).max()
        for _ in range(4):
            a = int(rng.uniform(0, len(bed) - len(shot) - 1))
            bed[a : a + len(shot)] += shot
    save(out, "amb_battle_bed/loop_a", bed, sr)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python tools/unreal/audio_prep_802.py <dir with <freesound id>.mp3 files> <out dir>")
    main(sys.argv[1], sys.argv[2])
