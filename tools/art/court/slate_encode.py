"""Assemble the locked plates, continue the smoke above the roof and encode."""

import json
import subprocess
from tempfile import NamedTemporaryFile
from pathlib import Path
from math import sin
import numpy as np
from PIL import Image

from house_clock import RISE
from slate_audio import save
from slate_clock import COUNT, FPS, ROOM, CUES, REGIONS, cropped

SIZE = (1920, 1080)
STILLS = ("previous", "split", "cold")
FILES = {"cover.webp"} | {
    name for h in REGIONS for name in [f"{h}.mp4", *(f"{s}{h}.webp" for s in STILLS)]
}


def rgb(path, size=SIZE):
    with Image.open(path) as img:
        if img.size != size:
            raise ValueError(path)
        return np.array(img.convert("RGB"))


def feather(x, y, w, h):
    a, b = np.ogrid[:h, :w]
    u = np.minimum(b, w - 1 - b) if x else w - 1 - b
    v = np.minimum(a, h - 1 - a) if y else h - 1 - a
    t = np.clip(np.minimum(u, v) / 32, 0, 1).astype("f")
    return (t * t * (3 - 2 * t))[..., None]


def plates(folder, height):
    x, y, w, h = REGIONS[height]
    blend = feather(x, y, w, h)
    still = rgb(folder / "0000.png")
    for i in range(COUNT):
        if i < CUES[0]:
            yield still
            continue
        current = folder / f"{i:04}.png"
        if not cropped(i):
            yield rgb(current)
            continue
        full = still.copy()
        patch = full[y : y + h, x : x + w]
        patch[:] = np.rint((1 - blend) * patch + blend * rgb(current, (w, h)))
        yield full


class Loft:
    """Upper curls only. The 3D solve supplies the occluded column at the eaves."""

    def __init__(self, root, folder, h):
        from deck_draw import view_matrix, Court
        from smoke_light import load

        self.project = Court.project.__get__(self)
        rec = json.loads((folder / "pose.json").read_bytes())
        if rec["height"] != h or rec["width"] != SIZE[0] or rec["sky"] != "sun":
            raise ValueError("Camera mismatch")
        self.eye = np.array(rec["eye"])
        self.right, self.up, self.back = view_matrix(rec)
        self.focal = rec["lens"] * SIZE[0] / 36
        self.sun = np.array(rec["sun"])
        self.field = load(root.parent / "Drift", h)
        # Both fixed views have clear air here. No foreground depth available.
        self.depth = np.full(SIZE[::-1], 1000, dtype="f")
        self.rgb = np.empty((*SIZE[::-1], 3), dtype="f")

    def draw(self, frame, base):
        from deck_draw import Court
        from smoke_light import light

        seconds = (frame - ROOM - RISE - 12) / FPS
        if seconds <= 0:
            return base
        rng = np.random.default_rng(714)
        source = np.array([481.666667, 577, 11.8109]) + [5.7, -3.35, 9.5]
        wind = np.array([0.69, 2.74, 4.4])
        self.bounds = []
        # Blend in approximate display-linear space after the Cycles view transform.
        self.rgb[:] = (base.astype("f") / 255) ** 2.2
        for index, born in enumerate(np.arange(0, seconds, 0.28)):
            t = seconds - born
            p = source + wind * t + rng.uniform(-0.58, 0.58, 3)
            p += self.right * (
                0.38 * sin(2.7 * t + seconds) + 0.15 * sin(t - 3 * seconds)
            )
            turn = rng.uniform(-2.9, 2.9) + t * 0.22
            size = (6.7 + t * 2.42) * rng.uniform(0.82, 1.15)
            alpha = min(t / 0.42, 1) * min(1, (born + 0.85) / 2.3) * 0.87
            tile = light(self.field, index % 4, min(t / 4.5, 1), self, turn)
            tile[..., :3] = tile[..., :3] * 1.44 + tile[..., 3:] * 0.009
            Court.layer(self, p, tile, size, alpha, 0.5, turn)
        return np.rint(np.clip(self.rgb, 0, 1) ** (1 / 2.2) * 255).astype("u1")


def encode(root, h, audio, ff):
    out = root / "light"
    out.mkdir(exist_ok=True)
    movie = root / f"movie{h}"
    loft = Loft(root, movie, h)
    for s in STILLS:
        source = movie if s == "cold" else root / f"final{h}"
        img = Image.fromarray(rgb(source / (s + ".png")))
        img.save(out / f"{s}{h}.webp", quality=95, method=5)
    sound = root / f"{h}.wav"
    save(audio, sound, h == 150)
    dest = out / f"{h}.mp4"
    cmd = [
        ff,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        "1920x1080",
        "-pix_fmt",
        "rgb24",
        "-framerate",
        str(FPS),
        "-i",
        "-",
        "-i",
        sound,
        "-threads",
        "4",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-g",
        str(4 * FPS),
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
    ]

    def frames():
        for i, plate in enumerate(plates(movie, h)):
            frame = loft.draw(i, plate)
            if h == 40 and i == 213:
                Image.fromarray(frame).resize(
                    (1280, 720), Image.Resampling.LANCZOS
                ).save(out / "cover.webp", quality=88, method=5)
            yield frame.tobytes()

    save_movie(cmd, frames(), dest)


def save_movie(cmd, frames, dest):
    # A decoder failure can look like a successful end of input to ffmpeg.
    # Replace the working copy only after both producer and encoder finish.
    with NamedTemporaryFile(dir=dest.parent, suffix=".mp4", delete=False) as out:
        path = Path(out.name)
    try:
        write_frames([*cmd, path], frames)
        path.replace(dest)
    finally:
        path.unlink(missing_ok=True)


def write_frames(cmd, frames):
    # Keep ffmpeg's diagnostics on stderr and surface its exit status even
    # when a failed encoder closes stdin before the last frame.
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        with proc:
            for frame in frames:
                proc.stdin.write(frame)
    except BrokenPipeError as error:
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, cmd) from error
        raise
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, cmd)
