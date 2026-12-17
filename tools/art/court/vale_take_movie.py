"""Combine the moving depth, colour and stereo passes in the Vale take."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

from junction_clock import COUNT, FPS, HERE, SKIES, VIEWS
from junction_review import audio, inspect, digest
from vale_take_clock import validate
from vale_take_view import Film

STOPS = (0, 50, 89, 121, 163, 232, "cold")
MOVIES = {str(h) + ".mp4" for h in VIEWS}
STILLS = {f"{sky}{h}_{name}.webp" for h in VIEWS for sky in SKIES for name in STOPS}
FILES = MOVIES | STILLS | {"cover.webp"}


def controls(root):
    spec = json.loads((HERE / "junction_review.json").read_bytes())
    folder = root.parent / "Junction/review"
    pins = {name: spec["media"][name] for name in sorted(MOVIES)}
    if folder.resolve() != folder or any(
        (folder / name).resolve() != folder / name or digest(folder / name) != pin
        for name, pin in pins.items()
    ):
        raise ValueError("Changed earlier movie")
    return pins


def footage(film):
    for frame in range(COUNT):
        result = film.cook(frame)
        if result.shape != (720, 1280, 3) or result.dtype != np.uint8:
            raise ValueError(f"Wrong frame {frame}")
        if frame % 24 == 0:
            print("Frame", frame, flush=True)
        yield result.tobytes()


def encode(root, h, ff):
    from slate_encode import save_movie

    if h not in VIEWS:
        raise ValueError("Camera height")
    sound = root / f"{h}.wav"
    pcm = audio(sound)
    source = Film(root.parent, root / f"view{h}", h)
    dest = root / "light" / f"{h}.mp4"
    cmd = [
        ff,
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        "1280x720",
        "-pix_fmt",
        "rgb24",
        "-framerate",
        str(FPS),
        "-i",
        "-",
        "-i",
        sound,
        "-threads",
        "5",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "16",
        "-g",
        str(FPS),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
    ]
    save_movie(cmd, footage(source), dest)
    inspect(dest, ff, pcm)


def proof(root, h):
    film = Film(root.parent, root / f"proof{h}", h, True)
    for sky in SKIES:
        for key in STOPS:
            f = COUNT - 1 if key == "cold" else key
            result = film.cook(f, f"{sky}-{key}")
            path = root / "light" / f"{sky}{h}_{key}.webp"
            image = Image.fromarray(result)
            image.save(path, quality=94, method=5)
            if sky == "sun" and h == 40 and key == 232:
                image.save(root / "light/cover.webp", quality=83, method=5)
            print(path.name, path.stat().st_size, flush=True)


def run():
    mode, path, scripts, height, ff = sys.argv[1:]
    h = int(height)
    if h not in VIEWS or mode not in ("proof", "film"):
        raise ValueError("Mode or camera")
    sys.path.append(str(Path(scripts).resolve(strict=True)))
    validate()
    root = Path(path).resolve(strict=True)
    controls(root)
    (root / "light").mkdir(exist_ok=True)
    if mode == "proof":
        proof(root, h)
    else:
        encode(root, h, Path(ff).resolve(strict=True))


if __name__ == "__main__":
    run()
