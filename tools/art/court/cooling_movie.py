"""One registered, sound-synchronised street take using the released shots."""

from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
from PIL import Image

from aftermath_compose import balance, viewpoint
from aftermath_clock import START, END as STOP
from cooling_clock import REGIONS, STEPS, TIMES, END, ease
from junction_clock import COUNT, FPS, HERE
from junction_review import SIZE
from vale_take_view import read


def locked(view, other):
    for key in ("eye", "right", "up", "back", "focal", "sun"):
        if not np.array_equal(getattr(view, key), getattr(other, key)):
            raise ValueError("Drifting shot")


def pinned(root, h):
    for folder, record in (("ValeTake", "vale_take"), ("Shear", "shear_review")):
        path = root.parent / folder / "review" / f"{h}.mp4"
        pins = json.loads((HERE / (record + ".json")).read_bytes())
        if sha256(path.read_bytes()).hexdigest() != pins["media"][path.name]:
            raise ValueError("Unselected camera pass")
        yield path


def frames(ff, path, n):
    cmd = [
        ff,
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "2",
        "-i",
        path,
        "-map",
        "0:v",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as pipe:
        for _ in range(n):
            data = pipe.stdout.read(720 * 1280 * 3)
            yield np.frombuffer(data, "u1").reshape(720, 1280, 3)
        if pipe.stdout.read(1) or pipe.wait() != 0:
            raise ValueError("Wrong film length")


def lead(h):
    # Only the resting lead. Keep the neighbouring vehicle's last flash.
    region = (745, 196, 306, 216) if h == 40 else (670, 282, 100, 96)
    x, y, w, d = region
    j, i = np.mgrid[:d, :w]
    a = np.minimum.reduce([j, i, w - 1 - i, d - 1 - j])
    return np.s_[y : y + d, x : x + w], ease(a.astype("f"), 0, 13 if h == 40 else 5)[
        ..., None
    ]


def stage(f):
    if (
        not TIMES
        or tuple(range(len(TIMES))) != STEPS
        or any(a >= b for a, b in zip(TIMES, TIMES[1:]))
        or TIMES[0] < 0
        or TIMES[-1] >= END
    ):
        raise ValueError("Invalid pose clock")
    if not 0 <= f < END:
        raise ValueError("Outside take")
    i = int(np.searchsorted(TIMES, f, side="right")) - 1
    return max(i, 0)


def feather(h):
    x, y, w, d = REGIONS[h]
    j, i = np.mgrid[:d, :w]
    r = np.minimum.reduce([j, i, w - 1 - i, d - 1 - j])
    return np.s_[y : y + d, x : x + w], ease(r.astype("f"), 1, 42 if h == 40 else 12)[
        ..., None
    ]


class Tail:
    def __init__(self, root, h):
        from cooling_light import Plume
        from grit_ground import surface, mark

        self.h = h
        self.folder = root / f"truck{h}"
        pose = json.loads((self.folder / "pose.json").read_bytes())
        view = viewpoint(self.folder, "pose", h, "street")
        self.plume = Plume(root.parent, view, np.array(pose["loader"]))
        base = root.parent / "Shear" / f"finalstill{h}"
        locked(view, viewpoint(base, "sun_street", h, "street"))
        for folder in [
            root.parent / "ValeTake" / f"view{h}",
            root.parent / "Shear" / f"moving{h}",
        ]:
            locked(view, viewpoint(folder, "pose", h, "street"))
        rgb, view.depth = read(base, "sun_street", SIZE)
        self.depth = view.depth
        self.cold = (rgb.astype("f") / 255) ** 2.2
        for cue in ("road", "verge"):
            with Image.open(
                root.parent / "Grit" / "Kit" / (cue + "_fallout.png")
            ) as image:
                mask = np.array(image)
            mark(self.cold, surface(view, cue, mask), 200, cue == "verge")
        self.leader, self.cover = lead(h)
        self.region, self.amount = feather(h)
        self.patch = {}
        self.lookup = balance(np.arange(256, dtype="u1")[:, None].repeat(3, axis=1))
        self.still = self.grade(self.cold)

    def grade(self, linear):
        raw = np.rint(np.clip(linear, 0, 1) ** (1 / 2.2) * 255).astype("u1")
        return self.lookup[raw, np.arange(3)]

    def read(self, i):
        if i not in self.patch:
            rgb, z = read(self.folder, f"{i:02}", REGIONS[self.h][2:])
            self.patch[i] = ((rgb.astype("f") / 255) ** 2.2, z)
        return self.patch[i]

    def draw(self, f):
        i = stage(f)
        rgb, z = self.read(i)
        if i < STEPS[-1]:
            alpha = float(ease(f, TIMES[i], TIMES[i + 1]))
            other, depth = self.read(i + 1)
            rgb = rgb * (1 - alpha) + other * alpha
            if alpha > 0.5:
                i += 1
                z = depth
        linear = self.cold.copy()
        box = self.region
        linear[box] += self.amount * (rgb - linear[box])
        self.depth[box] = z
        self.plume.prepare(i, self.depth)
        self.plume.draw(linear, f)
        return self.grade(linear)

    def compose(self, ff, root):
        raw, revised = pinned(root, self.h)
        old = frames(ff, raw, COUNT)
        new = frames(ff, revised, STOP - START)
        settled = None
        for f in range(END):
            if f % 24 == 0:
                print(self.h, f, flush=True)
            if f >= COUNT:
                yield self.draw(f)
                continue
            base = next(old)
            img = self.lookup[base, np.arange(3)]
            if START <= f < STOP:
                current = next(new)
                # Both takes still share the unbroken silhouette here. Hand
                # off the existing smoke before the vehicle changes shape.
                if f < START + 8:
                    weight = float(ease(f, START - 1, START + 8))
                    current = np.rint(current * weight + img * (1 - weight)).astype(
                        "u1"
                    )
                if f == STOP - 2:
                    # Last neutral exposure of the stationary lead. Keep the
                    # following one-frame flash out of the residual haze.
                    settled = current[self.leader].copy()
                yield current
                continue
            if f >= STOP:
                box = self.leader
                state = self.still[box]
                if f < STOP + 12:
                    w = float(ease(f, STOP - 2, STOP + 12))
                    state = settled * (1 - w) + state * w
                img[box] = np.rint(img[box] * (1 - self.cover) + state * self.cover)
            if f > 233:
                w = float(ease(f, 233, COUNT - 1))
                img = np.rint(img * (1 - w) + self.draw(f) * w).astype("u1")
            yield img
        for it in (old, new):
            if next(it, None) is not None:
                raise ValueError("Leftover frames")


def encode(film, root, ff):
    from slate_encode import save_movie
    from junction_review import decode_movie
    from cooling_audio import read as track

    h = film.h
    folder = root / "light"
    folder.mkdir(exist_ok=True)
    out = folder / f"{h}.mp4"
    wav = root / f"{h}.wav"
    cmd = [
        ff,
        "-nostdin",
        "-v",
        "error",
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
        wav,
        "-threads",
        "4",
        "-c:v",
        "libx264",
        "-crf",
        "15",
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
    save_movie(cmd, (frame.tobytes() for frame in film.compose(ff, root)), out)
    print(decode_movie(out, ff, track(wav), END)[1])
    (root / f"cost{h}.json").write_text(json.dumps(film.plume.report), encoding="utf8")


def main():
    root, ground, light, h, *frames = sys.argv[1:]
    sys.path.extend(str(Path(p).resolve(strict=True)) for p in (ground, light))
    root = Path(root).resolve(strict=True)
    h = int(h)
    film = Tail(root, h)
    if frames[:1] == ["encode"]:
        return encode(film, root, Path(frames[1]).resolve(strict=True))
    for f in map(int, frames):
        Image.fromarray(film.draw(f)).save(root / f"{h}-{f}.png")
        print(film.plume.report[-1], flush=True)


if __name__ == "__main__":
    main()
