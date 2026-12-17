"""Keep the original street events outside the revised patch and replace its depth."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

from junction_clock import SKIES, CENTRE, FPS
from junction_review import audio, SIZE
from junction_audio import RATE
from vale_take_view import Film, locate, read
from mobility import CONTACT, verify
from aftermath_clock import LEAD_XYZ, ANGLES, CASES, PATCH, START, END, MIX_IN, MIX_OUT


def viewpoint(folder, stem, h, angle):
    centre = CENTRE if angle == "street" else LEAD_XYZ
    rec = json.loads((folder / (stem + ".json")).read_bytes())
    view = locate(rec, h, centre=centre, angle=ANGLES[angle])
    x, y, _ = view.project(np.array(centre))
    if (
        abs(x - 640) + abs(y - 360) > 0.01
        or abs(view.right[2]) > 0.00001
        or view.up[2] < 0
    ):
        raise ValueError("Camera target or roll changed")
    return view


def balance(rgb):
    # One white balance for every vehicle and light. Preserve bright transients.
    ramp = np.arange(256, dtype="f")[:, None] / 255
    white = np.array([1.0, 1.046, 1.174])
    lut = np.clip(ramp * (1 + 2 * (white - 1) * (1 - ramp)), 0, 1)
    lut += 0.27 * (lut - 0.255) * lut * (1 - lut)
    return np.rint(np.clip(lut, 0, 1) * 255).astype("u1")[rgb, np.arange(3)]


def stills(root, h, *, revision=False):
    from grit_ground import surface, mark, EDGE
    from grit_kit import check

    folder = root / (f"finalstill{h}" if revision else f"still{h}")
    grit = root.parent / "Grit"
    check(grit)
    dust = {}
    for cue in ("road", "verge"):
        with Image.open(grit / "Kit" / (cue + "_fallout.png")) as src:
            if src.format != "PNG" or src.mode != "RGB" or src.size != (EDGE, EDGE):
                raise ValueError("Invalid fallout mask for " + cue)
            dust[cue] = np.array(src)
    for sky in SKIES:
        for angle in ANGLES:
            stem = sky + "_" + angle
            view = viewpoint(folder, stem, h, angle)
            for case in ("aftermath",) if revision else CASES:
                label = stem + "_" + case
                rgb, view.depth = read(folder, stem if revision else label, SIZE)
                linear = (rgb.astype("f") / 255) ** 2.2
                for cue, mask in dust.items():
                    mark(linear, surface(view, cue, mask), 200, cue == "verge")
                rgb = np.rint(np.clip(linear, 0, 1) ** (1 / 2.2) * 255).astype("u1")
                dst = root / "light" / f"{h}_{label}.webp"
                Image.fromarray(balance(rgb)).save(dst, quality=93, method=5)
            print(h, stem, flush=True)


def splice(plate, patch, region, alpha):
    x, y, w, h = region
    box = np.s_[y : y + h, x : x + w]
    rgb, z = plate
    dest = rgb[box]
    if (
        patch[0].shape != dest.shape
        or patch[1].shape != z[box].shape
        or alpha.shape != (h, w, 1)
    ):
        raise ValueError("Wrong footprint")
    dest[:] = np.rint(dest * (1 - alpha) + patch[0] * alpha).astype("u1")
    z[box] = patch[1]
    return rgb, z


def check_depth(frame, base, revised, weight):
    if base.shape != revised.shape or base.shape != weight.shape:
        raise ValueError("Depth or blend dimensions")
    change = abs(base - revised) > 0.03
    if (change & (weight < 0.999)).any():
        raise ValueError("Geometry change crosses the blended border")
    if frame == CONTACT and change.any():
        raise ValueError("Geometry changed on release frame")
    if frame >= CONTACT + 7 and not change.any():
        raise ValueError("Reused the old geometry")


class Revised(Film):
    def __init__(self, root, h):
        from slate_encode import feather

        super().__init__(root.parent, root.parent / "ValeTake" / f"view{h}", h)
        self.motion = root / f"move{h}"
        view = viewpoint(self.motion, "pose", h, "street")
        for attr in ("eye", "right", "up", "back", "sun", "points"):
            if not np.array_equal(getattr(view, attr), getattr(self.view, attr)):
                raise ValueError("Patch moved")
        self.region = PATCH[h]
        self.edge = feather(*self.region)

    def plate(self, frame, name=None):
        plate = super().plate(frame, name)
        if frame < CONTACT:
            return plate
        patch = read(self.motion, f"{frame:04}", self.region[2:])
        x, y, w, h = self.region
        check_depth(frame, plate[1][y : y + h, x : x + w], patch[1], self.edge[:, :, 0])
        return splice(plate, patch, self.region, self.edge)

    def frames(self):
        for f in range(START, END):
            if f % 12 == 0:
                print(self.view.height, f, flush=True)
            yield balance(self.cook(f)).tobytes()


def guide(root, h):
    pcm = audio(root / f"{h}.wav")
    earlier = audio(root.parent / "ValeTake" / f"{h}.wav")
    verify(root / "Kit", variant="aftermath")
    start = MIX_IN * RATE // FPS
    stop = MIX_OUT * RATE // FPS
    if (
        not np.array_equal(pcm[:start], earlier[:start])
        or not np.array_equal(pcm[stop:], earlier[stop:])
        or np.array_equal(pcm[start:stop], earlier[start:stop])
    ):
        raise ValueError("Expected only revised landing cues")
    return pcm[START * RATE // FPS : END * RATE // FPS]


def encode(root, h, ff, source, audio_folder):
    from slate_encode import save_movie
    from junction_review import decode_movie

    pcm = guide(audio_folder, h)
    dest = root / "light" / f"{h}.mp4"
    cmd = [
        ff,
        "-v",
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
        "-ss",
        str(START / FPS),
        "-t",
        str((END - START) / FPS),
        "-i",
        audio_folder / f"{h}.wav",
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
        "-af",
        "afade=t=in:d=0.012,afade=t=out:st=2.97:d=0.03",
        "-movflags",
        "+faststart",
    ]
    save_movie(cmd, source.frames(), dest)
    print(decode_movie(dest, ff, pcm, END - START)[1])


def clip(root, h, ff):
    encode(root, h, ff, Revised(root, h), root)


if __name__ == "__main__":
    mode, path, stage, height, ff = sys.argv[1:]
    sys.path.append(str(Path(stage).resolve(strict=True)))
    root = Path(path).resolve(strict=True)
    (root / "light").mkdir(exist_ok=True)
    if mode not in ("stills", "clip") or int(height) not in PATCH:
        raise ValueError("Unknown take")
    if mode == "stills":
        stills(root, int(height))
    else:
        clip(root, int(height), Path(ff).resolve(strict=True))
