"""Build, check and publish the single private player. No binaries go in Git."""

from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import NamedTemporaryFile
import wave

import numpy as np
from junction_audio import RATE, N
from junction_clock import (
    COUNT,
    FPS,
    HERE,
    SKIES,
    VIEWS,
    REGION,
    trace,
    CENTRE,
    ANGLE,
    BACK,
    LENS,
)

MOMENTS = {"before": "0000", "wall": "0112", "fire": "0226", "later": "cold"}
FILES = {f"{h}.mp4" for h in VIEWS} | {
    f"{sky}{h}-{moment}.webp" for sky in SKIES for h in VIEWS for moment in MOMENTS
}
SIZE = (1280, 720)
FEATHER = 18


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def png(path, size):
    with path.open("rb") as src:
        header = src.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:]) != size:
        raise ValueError(f"Wrong shape {path}")
    return path


def frames(folder, height):
    if height not in VIEWS:
        raise ValueError(height)
    size = SIZE if height == 40 else REGION[2:]
    for i in range(COUNT):
        png(folder / f"{i:04}.png", size)
    if height == 150:
        png(folder / "base.png", SIZE)


def audio(path):
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()) != (
            2,
            2,
            RATE,
            N,
        ):
            raise ValueError("Expected full stereo track " + str(path))
        pcm = np.frombuffer(f.readframes(N), "<i2").reshape(N, 2)
    if not np.all(np.std(pcm, axis=0) > 100) or np.array_equal(pcm[:, 0], pcm[:, 1]):
        raise ValueError("Empty or mono track")
    return pcm


def render_stills(root, dest, ff):
    for sky in SKIES:
        for h in VIEWS:
            folder = root / (("print" if sky == "sun" else sky) + str(h))
            for key, stem in MOMENTS.items():
                src = png(folder / (stem + ".png"), SIZE)
                out = dest / f"{sky}{h}-{key}.webp"
                subprocess.run(
                    [
                        ff,
                        "-nostdin",
                        "-v",
                        "error",
                        "-n",
                        "-i",
                        src,
                        "-frames:v",
                        "1",
                        "-quality",
                        "91",
                        out,
                    ],
                    check=True,
                )


def edges(folder, ff):
    # Check the feather against both the static background and patch frame
    # zero. A displaced vehicle leaves a large local difference on this rim.
    x, y, w, h = REGION

    def read(path, opts):
        a = subprocess.check_output(
            [
                ff,
                "-v",
                "error",
                "-xerror",
                "-nostdin",
                "-i",
                path,
                *opts,
                "-pix_fmt",
                "gray",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        return np.frombuffer(a, np.uint8).reshape(-1, h, w)

    base = read(folder / "base.png", ["-vf", f"crop={w}:{h}:{x}:{y}"])[0]
    seq = read(folder / "%04d.png", [])
    if len(seq) != COUNT:
        raise ValueError("Unexpected number of wide frames")
    yy, xx = np.ogrid[:h, :w]
    rim = (np.minimum(yy, h - yy - 1) < FEATHER) | (
        np.minimum(xx, w - xx - 1) < FEATHER
    )
    grey = seq[:, rim].astype("f")
    mismatch = abs(grey - base[rim])
    moving = abs(grey - grey[0])
    if mismatch.mean(axis=1).max() > 4 or moving.max() > 52:
        raise ValueError(f"Inspect wide-shot seam {mismatch.mean()} {moving.max()}")
    print(
        "Wide border max drift",
        moving.max(),
        "mean difference",
        round(float(mismatch.mean()), 2),
    )


def film(root, dest, ff, h):
    folder = root / f"sun{h}"
    frames(folder, h)
    wav = root / f"{h}.wav"
    pcm = audio(wav)
    out = dest / f"{h}.mp4"
    args = [
        ff,
        "-nostdin",
        "-v",
        "error",
        "-n",
        "-framerate",
        str(FPS),
        "-i",
        folder / "%04d.png",
        "-i",
        wav,
    ]
    if h == 150:
        edges(folder, ff)
        x, y, _, _ = REGION
        # Blend the outer 18 pixels into the static background. All moving
        # objects, including the approach, stay inside the opaque part.
        filt = (
            "[0:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
            f"a='255*clip(min(min(X,W-1-X),min(Y,H-1-Y))/{FEATHER},0,1)':i=nearest[patch];"
            f"[2:v][patch]overlay={x}:{y}:shortest=1:format=rgb[view]"
        )
        args += [
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-i",
            folder / "base.png",
            "-filter_complex",
            filt,
            "-map",
            "[view]",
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
        "-preset",
        "medium",
        "-crf",
        "17",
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
        out,
    ]
    subprocess.run(args, check=True)
    inspect(out, ff, pcm)


def screen(point, h):
    # Exact perspective projection in the 320 x 180 decoded check frames.
    back = BACK[h]
    dx, dy, dz = np.subtract(point, CENTRE)
    along = dx * np.cos(ANGLE) + dy * np.sin(ANGLE)
    across = -dx * np.sin(ANGLE) + dy * np.cos(ANGLE)
    length = np.hypot(h, back)
    depth = length - (back * along + h * dz) / length
    scale = 320 * LENS / 36 / depth
    return round(160 + across * scale), round(
        90 + (h * along - back * dz) / length * scale
    )


def local_change(pixels, frame, point, h):
    x, y = screen(point, h)
    r = 9 if h == 40 else 4
    if not r <= x < 320 - r or not r <= y < 180 - r:
        raise ValueError("Cue outside camera")
    box = pixels[frame - 1 : frame + 1, y - r : y + r + 1, x - r : x + r + 1]
    return round(float(abs(box[1] - box[0]).max()))


def decode_movie(path, ff, pcm, frames):
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    video, sound = json.loads(
        subprocess.check_output(
            [probe, "-v", "error", "-show_streams", "-of", "json", path]
        )
    )["streams"]
    if (
        video["codec_name"] != "h264"
        or (video["width"], video["height"]) != SIZE
        or video["avg_frame_rate"] != f"{FPS}/1"
        or int(video["nb_frames"]) != frames
        or sound["codec_name"] != "aac"
        or sound["channels"] != 2
        or int(sound["sample_rate"]) != RATE
        or any(abs(float(s["duration"]) - frames / FPS) > 0.002 for s in (video, sound))
    ):
        raise ValueError("Wrong film format " + str(path))
    decode = [ff, "-v", "error", "-xerror", "-nostdin", "-i", path]
    raw = subprocess.check_output(
        [
            *decode,
            "-map",
            "0:v",
            "-vf",
            "scale=320:180",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    pixels = np.frombuffer(raw, np.uint8).reshape(frames, 180, 320).astype("f")
    raw = subprocess.check_output([*decode, "-map", "0:a", "-f", "s16le", "-"])
    track = np.frombuffer(raw, "<i2").reshape(-1, 2)[: len(pcm)]
    corr = [float(np.corrcoef(a, b)[0, 1]) for a, b in zip(track.T, pcm.T, strict=True)]
    if not all(r > 0.94 for r in corr):
        raise ValueError("Stereo drift " + str(path))
    return pixels, corr


def inspect(path, ff, pcm):
    pixels, corr = decode_movie(path, ff, pcm, COUNT)
    events = trace()
    h = int(path.stem)
    arrivals = [local_change(pixels, e["contact"], e["to_m"], h) for e in events]
    flashes = [local_change(pixels, e["departure"], e["from_m"], h) for e in events]
    if (
        min(flashes) < 42
        or min(arrivals) < 42
        or np.mean(abs(pixels[0] - pixels[-1])) < 0.18
    ):
        raise ValueError(f"Motion cue missing {flashes} {arrivals}")
    print(
        path.name,
        "source",
        flashes,
        "contact",
        arrivals,
        "audio",
        [round(x, 5) for x in corr],
    )
    return pixels


def aftermath(stills, sky, h):
    # The three street scars stay in the cold view. Only the cab should
    # brighten strongly between the cold state and the late fire frame.
    cold = stills[sky, "later"]
    change = abs(cold - stills[sky, "before"])
    glow = stills[sky, "fire"] - cold
    events = trace()
    cab = max(row["contact"] for row in events if row["group"] == "cab")
    for row in events:
        if row["contact"] != cab and row["group"] != "street":
            continue
        x, y = screen(row["to_m"], h)
        r = 5 if h == 40 else 2
        window = np.s_[y - r : y + r + 1, x - r : x + r + 1]
        if change[window].mean() < 8:
            raise ValueError(f"Missing change {sky} {h} at {row['contact']}")
        if (glow[window].max() > 45) != (row["contact"] == cab):
            raise ValueError(f"Unexpected late glow {sky} {h} at {row['contact']}")


def check_still(path, ff):
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    meta = json.loads(
        subprocess.check_output(
            [
                probe,
                "-v",
                "error",
                "-select_streams",
                "v",
                "-show_entries",
                "stream=codec_name,width,height",
                "-of",
                "json",
                path,
            ]
        )
    )
    if meta["streams"] != [dict(codec_name="webp", width=SIZE[0], height=SIZE[1])]:
        raise ValueError(f"Expected one {SIZE} WebP image at {path}")


def evidence(root, ff):
    dest = root / "review"
    for h in VIEWS:
        pixels = inspect(dest / f"{h}.mp4", ff, audio(root / f"{h}.wav"))
        stills = {}
        for sky in SKIES:
            for key, frame in MOMENTS.items():
                path = dest / f"{sky}{h}-{key}.webp"
                check_still(path, ff)
                raw = subprocess.check_output(
                    [
                        ff,
                        "-v",
                        "error",
                        "-xerror",
                        "-nostdin",
                        "-i",
                        path,
                        "-pix_fmt",
                        "gray",
                        "-f",
                        "rawvideo",
                        "-",
                    ]
                )
                stills[sky, key] = (
                    np.frombuffer(raw, np.uint8)
                    .reshape(180, 4, 320, 4)
                    .mean(axis=(1, 3))
                )
                if sky == "sun" and frame != "cold":
                    # Independent full-frame exports must agree with the crop,
                    # including the approach from the lower left.
                    error = np.mean(abs(pixels[int(frame)] - stills[sky, key]))
                    if error > 6:
                        raise ValueError(f"Camera mismatch {path} {error}")
            aftermath(stills, sky, h)
            if np.mean(abs(stills[sky, "before"] - stills[sky, "later"])) < 0.16:
                raise ValueError("Missing persistent damage")
        if np.mean(abs(stills["sun", "before"] - stills["cloud", "before"])) < 2:
            raise ValueError("Identical skies")
    return {name: digest(dest / name) for name in sorted(FILES)}


def page(pins):
    if set(pins) != FILES:
        raise ValueError("Incomplete review")
    raw = (HERE / "junction_review.html").read_text(encoding="utf8")
    if raw.count("__MEDIA__") != 1:
        raise ValueError("Bad media slot")
    return raw.replace(
        "__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":"))
    ).encode()


def site_for(root):
    # This tool runs either in the repository or a source-only art worktree
    # under its shared Saved/Court. Never derive a write target from an
    # arbitrary ancestor of a command-line path.
    repo = HERE.parents[2]
    saved = repo / "Saved"
    if repo.parent.name == "Court" and repo.parent.parent.name == "Saved":
        saved = repo.parent.parent
    expected = saved / "Court/Organic/Junction"
    site = saved / "Art"
    if root.resolve() != expected or site.resolve() != site:
        raise ValueError(
            "Publish only the private Saved/Court/Organic/Junction release"
        )
    if not (site / "index.html").is_file() or not (site / "latest.js").is_file():
        raise ValueError("Missing main gallery")
    return site


def publish(root, pins):
    site = site_for(root)
    expected = json.loads((HERE / "junction_review.json").read_bytes())
    html = page(pins)
    if pins != expected["media"] or sha256(html).hexdigest() != expected["html"]:
        raise ValueError("Unreviewed media or page")
    temp = None
    try:
        with NamedTemporaryFile(
            dir=site, prefix="junction-", suffix=".new", delete=False
        ) as stream:
            temp = Path(stream.name)
            stream.write(html)
        temp.replace(site / "junction.html")
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    command, folder, exe = sys.argv[1:]
    root = Path(folder).resolve()
    dest = root / "review"
    if command in ("stills", "40", "150"):
        dest.mkdir(exist_ok=True)
        if command == "stills":
            render_stills(root, dest, exe)
        else:
            film(root, dest, exe, int(command))
    elif command in ("verify", "publish"):
        pins = evidence(root, exe)
        if command == "verify":
            record = {"html": sha256(page(pins)).hexdigest(), "media": pins}
            (root / "candidate.json").write_text(
                json.dumps(record, indent=2) + "\n", encoding="utf8"
            )
        else:
            publish(root, pins)
    else:
        raise ValueError(command)
