"""Build the matched private comparison with a common approach at each height."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import wave

import numpy as np

from junction_clock import BACK, LENS, trace
from junction_review import FEATHER, SIZE, check_still, png, site_for
from mobility import (
    ANGLE,
    CONTACT,
    FIRST,
    FOCUS,
    FPS,
    HERE,
    LAST,
    REGION,
    TAKES,
    VIEWS,
    digest,
    through,
    verify,
)
from mobility_audio import RATE, LENGTH, check_pair

TOTAL = LAST - FIRST + 1
FILES = {f"{take}{h}.mp4" for take in TAKES for h in VIEWS} | {"impact.webp"}
LINK = "mobility.html"


def sources(root, take, h):
    if h not in VIEWS or take not in TAKES:
        raise ValueError("Unknown film")
    size = SIZE if h == 40 else REGION[2:]
    if h == 150:
        png(root / "hold150/base.png", SIZE)
    return [
        png(root / f"{'hold' if f < CONTACT else take}{h}" / f"{f:04}.png", size)
        for f in range(FIRST, LAST + 1)
    ]


def track(path):
    with wave.open(str(path), "rb") as src:
        if (
            src.getnchannels(),
            src.getframerate(),
            src.getsampwidth(),
            src.getnframes(),
        ) != (2, RATE, 2, LENGTH):
            raise ValueError("Expected six-second stereo")
        raw = np.frombuffer(src.readframes(LENGTH), "<i2").reshape(LENGTH, 2)
        if raw.std() < 120 or np.array_equal(raw[:, 0], raw[:, 1]):
            raise ValueError("Invalid sound")
        return raw


def edge_check(root, take, ff):
    x, y, w, h = REGION

    def read(file, flags):
        data = subprocess.check_output(
            [
                ff,
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                *flags,
                "-i",
                file,
                "-pix_fmt",
                "gray",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        return np.frombuffer(data, np.uint8)

    full = read(root / "hold150/base.png", []).reshape(720, 1280)
    base = full[y : y + h, x : x + w]
    yy, xx = np.ogrid[:h, :w]
    outer = (np.minimum(yy, h - 1 - yy) < FEATHER) | (
        np.minimum(xx, w - 1 - xx) < FEATHER
    )
    first = FIRST if take == "hold" else CONTACT
    frames = read(root / f"{take}150/%04d.png", ["-start_number", str(first)]).reshape(
        LAST - first + 1, h, w
    )
    delta = abs(frames[:, outer].astype("f") - base[outer])
    if delta.mean(axis=1).max() > 5 or delta.max() > 60:
        raise ValueError(f"Inspect the wide boundary {take}: {delta.max()}")
    print(take, "seam peak", delta.max(), "mean", round(float(delta.mean()), 2))


def encode(root, take, h, ff):
    frames = sources(root, take, h)
    dest = root / "encoded"
    dest.mkdir(exist_ok=True)
    label = f"{take}{h}"
    audio = root / (label + ".wav")
    track(audio)
    args = [
        ff,
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-xerror",
        "-f",
        "image2pipe",
        "-framerate",
        str(FPS),
        "-vcodec",
        "png",
        "-i",
        "pipe:0",
        "-i",
        audio,
    ]
    if h == 150:
        edge_check(root, take, ff)
        x, y, _, _ = REGION
        filt = (
            "[0:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
            f"a='255*clip(min(min(X,W-1-X),min(Y,H-1-Y))/{FEATHER},0,1)':i=nearest[patch];"
            f"[2:v][patch]overlay={x}:{y}:shortest=1:format=rgb[video]"
        )
        args += [
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-i",
            root / "hold150/base.png",
            "-filter_complex",
            filt,
            "-map",
            "[video]",
        ]
    else:
        args += ["-map", "0:v"]
    args += [
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-threads",
        "5",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "17",
        "-g",
        str(FPS),
        "-force_key_frames",
        str((CONTACT - FIRST) / FPS),
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        dest / (label + ".mp4"),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        try:
            for frame in frames:
                proc.stdin.write(frame.read_bytes())
        finally:
            proc.stdin.close()
        if proc.wait() != 0:
            raise ValueError("Encoder failed")
    if label == "hold40":
        subprocess.run(
            [
                ff,
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-i",
                frames[CONTACT - FIRST],
                "-frames:v",
                "1",
                "-quality",
                "91",
                dest / "impact.webp",
            ],
            check=True,
        )
    inspect(root, take, h, ff)


def screen(point, h):
    dx, dy, dz = np.subtract(point, FOCUS)
    along = dx * np.cos(ANGLE) + dy * np.sin(ANGLE)
    across = -dx * np.sin(ANGLE) + dy * np.cos(ANGLE)
    distance = np.hypot(h, BACK[h])
    depth = distance - (BACK[h] * along + h * dz) / distance
    scale = 640 * LENS / 36 / depth
    return round(320 + across * scale), round(
        180 + (h * along - BACK[h] * dz) / distance * scale
    )


def window(p, h, r):
    x, y = screen(p, h)
    if not r <= x < 640 - r or not r <= y < 360 - r:
        raise ValueError("Off-screen")
    return np.s_[y - r : y + r + 1, x - r : x + r + 1]


def peaks(pixels, h):
    result = []
    for row in trace():
        if row["departure"] <= FIRST or row["contact"] > LAST:
            continue
        for signal, where in (("departure", "from_m"), ("contact", "to_m")):
            i = row[signal] - FIRST
            box = window(row[where], h, 16 if h == 40 else 6)
            result.append(round(float(abs(pixels[i][box] - pixels[i - 1][box]).max())))
    if len(result) != 14 or min(result) < 42:
        raise ValueError(f"Missing cue {result}")
    return result


def inspect(root, take, h, ff):
    label = f"{take}{h}"
    movie = root / "encoded" / (label + ".mp4")
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    video, audio = json.loads(
        subprocess.check_output(
            [probe, "-v", "error", "-show_streams", "-of", "json", movie]
        )
    )["streams"]
    if (
        video["codec_name"] != "h264"
        or (video["width"], video["height"]) != SIZE
        or int(video["nb_frames"]) != TOTAL
        or video["avg_frame_rate"] != f"{FPS}/1"
        or audio["codec_name"] != "aac"
        or int(audio["sample_rate"]) != RATE
        or audio["channels"] != 2
        or any(abs(float(s["duration"]) - TOTAL / FPS) > 0.002 for s in (video, audio))
    ):
        raise ValueError("Wrong film format " + label)
    decode = [ff, "-v", "error", "-xerror", "-nostdin", "-i", movie]
    raw = subprocess.check_output(
        [
            *decode,
            "-map",
            "0:v",
            "-vf",
            "scale=640:360",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    pixels = np.frombuffer(raw, np.uint8).reshape(TOTAL, 360, 640).astype("f")
    pcm = track(root / (label + ".wav"))
    raw = subprocess.check_output([*decode, "-map", "0:a", "-f", "s16le", "-"])
    actual = np.frombuffer(raw, "<i2").reshape(-1, 2)[:LENGTH]
    corr = [
        float(np.corrcoef(a, b)[0, 1]) for a, b in zip(pcm.T, actual.T, strict=True)
    ]
    if not all(v > 0.94 for v in corr):
        raise ValueError("Audio alignment")
    cues = peaks(pixels, h)
    print(
        label,
        "matched cues",
        len(cues),
        "min luma delta",
        min(cues),
        "stereo",
        round(min(corr), 5),
    )
    return pixels


def outcome_windows(h):
    def centre(x):
        return (501.62 + x * np.cos(1.769), 585.26 + x * np.sin(1.769), 13.4)

    radius = 17 if h == 40 else 6
    return (window(centre(0), h, radius), window(centre(through(LAST)), h, radius))


def compare(a, b, h):
    pre = CONTACT - FIRST
    initial = abs(a[:pre] - b[:pre]).mean(axis=(1, 2)).max()
    if initial > 1.35:
        raise ValueError("Different approach")

    # One outcome should remain at its resting position while the other
    # crosses the road ahead. Look in both projected windows after clearing.
    change = abs(a[-1] - b[-1])
    home, ahead = outcome_windows(h)
    difference = [change[box].mean() for box in (home, ahead)]
    if min(difference) < 9:
        raise ValueError(f"Missing outcome {difference}")
    forward = abs(b[-1][ahead] - b[-22][ahead]).mean()
    stopped = abs(a[-1][home] - a[-22][home]).mean()
    if forward < stopped + 5:
        raise ValueError(f"Check mobility order {forward} {stopped}")
    print(
        h,
        "approach",
        round(float(initial), 3),
        "stop/move",
        [round(float(v), 2) for v in (stopped, forward)],
    )


def light_check(sun, cloud, movie):
    # A separate full render catches motion outside the 150 m crop.
    if abs(sun - movie).mean() > 6:
        raise ValueError("Film does not match the full-field still")
    if abs(sun - cloud).mean() < 2:
        raise ValueError("Missing lighting change")


def lighting(root, ff, h, take, pixels, proof):
    for f in (CONTACT + 12, LAST):
        stills = []
        for sky in ("sun", "cloud"):
            file = png(root / f"guard{take}{h}" / f"{sky}-{f:04}.png", SIZE)
            raw = subprocess.check_output(
                [
                    ff,
                    "-nostdin",
                    "-v",
                    "error",
                    "-xerror",
                    "-i",
                    file,
                    "-vf",
                    "scale=640:360",
                    "-pix_fmt",
                    "gray",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            )
            stills.append(np.frombuffer(raw, np.uint8).reshape(360, 640).astype("f"))
            proof[file.relative_to(root).as_posix()] = digest(file)
        sun, cloud = stills
        light_check(sun, cloud, pixels[f - FIRST])
    return cloud


def evidence(root, ff):
    verify(root / "Kit")
    proof = {}
    for h in VIEWS:
        check_pair(*(track(root / f"{take}{h}.wav") for take in TAKES))
        a, b = (inspect(root, take, h, ff) for take in TAKES)
        compare(a, b, h)
        overcast = [
            lighting(root, ff, h, take, frames, proof)
            for take, frames in zip(TAKES, (a, b), strict=True)
        ]
        change = abs(overcast[0] - overcast[1])
        contrast = [float(change[box].mean()) for box in outcome_windows(h)]
        print(h, "overcast final difference", [round(v, 2) for v in contrast])
        if min(contrast) < 6:
            raise ValueError("Check both positions under cloud")
    if len(set(proof.values())) != 16:
        raise ValueError("Incomplete lighting check")
    check_still(root / "encoded/impact.webp", ff)
    return {name: digest(root / "encoded" / name) for name in sorted(FILES)}, proof


def page(pins):
    if set(pins) != FILES or len(set(pins.values())) != len(FILES):
        raise ValueError("Incomplete review")
    html = (HERE / "mobility_review.html").read_text(encoding="utf8")
    if html.count("__MEDIA__") != 1:
        raise ValueError("Wrong template")
    return html.replace(
        "__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":"))
    ).encode()


def gallery(root):
    # Reuse the junction publisher's guard on the shared private art directory.
    site = site_for(root.parent / "Junction")
    if root.resolve() != site.parent / "Court/Organic/Mobility":
        raise ValueError("Unexpected release directory")
    return site


def check_snapshot(folder, pins):
    if set(pins) != FILES:
        raise ValueError("Incomplete release manifest")
    if folder.resolve() != folder:
        raise ValueError(
            f"Expected a direct release directory, got {folder} -> {folder.resolve()}"
        )
    for name in sorted(FILES):
        path = folder / name
        if path.resolve() != path or not path.is_file() or digest(path) != pins[name]:
            raise ValueError(f"Changed release media: {name}")


def snapshot(root, pins):
    # The player and gallery share one write-once copy. Never point playback
    # at the encoder's work directory or replace an earlier private release.
    root = root.resolve(strict=True)
    dest = root / "review"
    if not dest.exists():
        with TemporaryDirectory(dir=root) as directory:
            stage = Path(directory) / "review"
            stage.mkdir()
            for name in sorted(FILES):
                (stage / name).write_bytes((root / "encoded" / name).read_bytes())
            check_snapshot(stage, pins)
            try:
                stage.rename(dest)
            except OSError as error:
                # Another publisher may have installed the same release.
                # Only accept the winner after checking every expected byte.
                if not dest.is_dir():
                    raise OSError(
                        f"Could not install the release at {dest}: {error}"
                    ) from error
    check_snapshot(dest, pins)
    return dest


def release(root, ff, publish):
    from hashlib import sha256

    if publish:
        site = gallery(root)
    pins, proof = evidence(root, ff)
    content = page(pins)
    record = dict(html=sha256(content).hexdigest(), media=pins, lighting=proof)
    if not publish:
        (root / "candidate.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        return
    if record != json.loads((HERE / "mobility_review.json").read_bytes()):
        raise ValueError("Not reviewed")
    published = snapshot(root, pins)
    temp = None
    try:
        with NamedTemporaryFile(dir=site, suffix=".new", delete=False) as out:
            temp = Path(out.name)
            out.write(content)
        check_snapshot(published, pins)
        temp.replace(site / LINK)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    command, folder, exe = sys.argv[1:]
    root = Path(folder).resolve()
    if command in ("verify", "publish"):
        release(root, exe, command == "publish")
    elif command in {f"{take}{h}" for take in TAKES for h in VIEWS}:
        encode(root, command[:4], int(command[4:]), exe)
    else:
        raise ValueError(command)
