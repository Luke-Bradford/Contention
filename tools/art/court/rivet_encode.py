"""Encode the held game cameras with a private, timing-matched audio guide."""

from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np

from armour_audio import bank, BEDS, MOTOR, WEIGHT, cue_start
from brew_encode import frame_bytes
from exchange_audio import RATE, stereo
from rivet_bake import read
from rivet_clock import ARRIVAL, contacts, FPS, FRAMES, HZ, YAW
from vale_break_film import add_clip


def mix(cuts, h, frames):
    if h not in (40, 150):
        raise ValueError("Unknown view")
    n = FRAMES*RATE//FPS
    time = np.arange(n)/RATE
    delta = time-ARRIVAL/HZ
    bus = stereo(.12*cuts[BEDS["air"]][:n], 0.)
    fade = np.interp(delta, [-1., 0., .19, .52], [1., 1., .28, 0.])
    bus += stereo(.32*cuts[MOTOR][:n]*fade, 0.)

    def sync(name, step, gain, x):
        raw = cuts[name]
        at = round((ARRIVAL+step)*RATE/HZ) - cue_start(raw, name)
        # Facing south, the east side is screen left.
        side = max(-.75, min(.75, -x*.013/h))
        add_clip(bus, at, stereo(raw*gain, side))

    # Simultaneous arrival. One pressure pulse and two distinct metal layers.
    sync(WEIGHT, 0, .82, 0.)
    sync("802/wav/hit_pen/pen_1", 0, .96, frames[0][0])
    sync("802/wav/impact_metal/metal_a_2", 0, .55, frames[0][0])
    for i, (step, force, x) in enumerate(contacts(frames)):
        cue = ("metal_b_2", "metal_a_0", "metal_a_1")[i % 3]
        sync("802/wav/impact_metal/"+cue, step, min(.72, .0021*force), x)
    dry = bus.copy()
    for delay, gain in ((3024, .13), (6601, .085), (11413, .049)):
        add_clip(bus, delay, dry[:, ::-1]*gain)
    if h == 150:
        for channel in range(2):
            bus[:, channel] = .62*np.convolve(bus[:, channel], np.ones(5)/5, mode="same")
    fade = np.interp(time, [0., .06, 3.79, 4.], [0., 1., 1., 0.])
    return np.rint(26500*np.tanh(1.42*bus)*fade[:, None]).astype("<i2")


def encode(root, src, output, work, ffmpeg):
    # Keep a failed or interrupted encode off the final path.
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        pair = Path(tmp) / "films"
        render_pair(root, src, pair, work, ffmpeg)
        pair.rename(output)


def render_pair(root, src, output, work, ffmpeg):
    frames = read((root / "rivet.txt").read_text(encoding="ascii"))[0]
    cuts = bank(work)
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as folder:
        for h in (40, 150):
            audio = Path(folder)/f"Rivet{h}.wav"
            target = output/f"Rivet{h}.mp4"
            with wave.open(str(audio), "wb") as sound:
                sound.setparams((2, 2, RATE, 0, "NONE", ""))
                sound.writeframes(mix(cuts, h, frames).tobytes())
            args = [ffmpeg, "-nostdin", "-xerror", "-loglevel", "error", "-n",
                    "-f", "image2pipe", "-vcodec", "png", "-framerate", str(FPS), "-i", "pipe:0",
                    "-i", str(audio), "-c:v", "libx264", "-threads", "4", "-preset", "medium",
                    "-pix_fmt", "yuv420p", "-crf", "16", "-g", str(FPS),
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(target)]
            with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
                for i in range(FRAMES):
                    png = frame_bytes(src/f"Shot{i:03d}_{h}_{YAW}.png")
                    if png[16:24] != (1920).to_bytes(4, "big")+(1080).to_bytes(4, "big"):
                        raise ValueError("Expected the native 1080p review camera")
                    proc.stdin.write(png)
                proc.stdin.close()
                if proc.wait():
                    raise RuntimeError("Encoder failed")


if __name__ == "__main__":
    encode(*(Path(v) for v in sys.argv[1:]))
