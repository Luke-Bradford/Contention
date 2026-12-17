"""Use the exported street dust in the same eight-second shot as #975."""

from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image

from grit_audio import sound
from grit_kit import check, load
from grit_view import original, View, compose, SIZE
from slate_encode import save_movie
from street_verify import sha, HERE
from street_timing import BEATS, FPS, FRAMES, plate

SAMPLES = (25, 29, 33, 41, 49, 54, 57, 61, 66, 73, 80, 94, 108, 125, 191)


def source(root):
    folder = root.parent / "StreetDamage"
    pins = json.loads((HERE / "street_review.json").read_bytes())
    for name, digest in pins.items():
        if sha(folder / "review" / name) != digest:
            raise ValueError("Changed control")
    return folder


def footage(root, h, view, fields, label):
    folder = source(root)
    costs = []
    still = None
    for f in range(FRAMES):
        if plate(f) != 0 or still is None:
            base = original(folder, h, f)
            if not f:
                still = base
        else:
            base = still
        if f <= BEATS["road"]:
            frame, stats = base, []
        else:
            frame, stats = compose(view, base, fields, f)
        if label == "40" and f == 59:
            Image.fromarray(frame).save(
                root / "light" / "cover.webp", quality=91, method=5
            )
        area = sum(a for a, b in stats)
        live = sum(b for a, b in stats)
        costs.append([len(stats), area, live])
        if f in SAMPLES:
            Image.fromarray(frame).save(root / f"take{label}-{f}.png")
            print(h, f, area, live, flush=True)
        yield frame.tobytes()
    (root / f"cost{label}.json").write_text(json.dumps(costs), encoding="utf8")


def encode(root, label, ff, audio):
    h = {"40": 40, "150": 150, "four": 40}[label]
    view = View(root, h)
    fields = load(root, view, label != "40")
    wav = root / f"{label}.wav"
    sound(audio, wav, fields, h == 150)
    folder = root / "light"
    folder.mkdir(exist_ok=True)
    dest = folder / f"{label}.mp4"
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
        wav,
        "-threads",
        "4",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-g",
        str(FPS * 3),
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
    ]
    save_movie(cmd, footage(root, h, view, fields, label), dest)


def compare(root):
    report = {}
    costs = {}
    for label in ("40", "four", "150"):
        data = np.asarray(json.loads((root / f"cost{label}.json").read_bytes()))
        if (
            data.shape != (FRAMES, 3)
            or (data < 0).any()
            or (data[:, 2] > data[:, 1]).any()
        ):
            raise ValueError("Missing area samples")
        costs[label] = data
        area = data[:, 1] / np.prod(SIZE)
        report[label] = dict(
            peak=round(float(area.max()), 4),
            mean=round(float(area.mean()), 4),
            max_planes=int(data[:, 0].max()),
            active_frames=int((area > 0).sum()),
        )
    for h, label in ((40, "four"), (150, "150")):
        report[f"comparison_{h}"] = compare_at(root, h, label, costs)
    (root / "grit_cost.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def compare_at(root, h, label, costs):
    # Hold camera, ground marks and the number of flying grains constant.
    view = View(root, h)
    fields = load(root, view, False)
    folder = source(root)
    results = []
    for f in SAMPLES:
        base = original(folder, h, f)
        full, stats = compose(view, base, fields, f)
        if h == 40:
            with Image.open(root / f"take40-{f}.png") as img:
                if (
                    not np.array_equal(full, np.asarray(img))
                    or sum(a for a, b in stats) != costs["40"][f, 1]
                ):
                    raise ValueError("Changed near reference")
        with Image.open(root / f"take{label}-{f}.png") as img:
            coarse = np.asarray(img)
        a, b = (abs(v.astype("f") - base).max(axis=-1) for v in (full, coarse))
        active = np.maximum(a, b) > 3
        delta = abs(full.astype("f") - coarse)
        count = int(active.sum())
        if count == 0:
            raise ValueError("Missing material response")
        results.append(
            dict(
                frame=f,
                full=sum(a for a, b in stats),
                coarse_area=int(costs[label][f, 1]),
                live=int((a > 3).sum()),
                reduced=int((b > 3).sum()),
                mean_delta=round(float(delta[active].mean()), 3),
            )
        )
    return results


if __name__ == "__main__":
    command, path, *args = sys.argv[1:]
    root = Path(path).resolve(strict=True)
    check(root)
    if command == "compare" and not args:
        compare(root)
    elif command == "encode":
        h, ff, audio = args
        encode(root, h, ff, Path(audio).resolve(strict=True))
    else:
        raise ValueError(command)
