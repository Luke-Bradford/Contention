"""Build a single dated comparison from the two staged Vale releases."""

from contextlib import ExitStack, suppress
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np
from house_audio import RATE, read, save, mix
from house_cards import check_cards
from house_clock import COUNT, FPS, HERE, HIT, REGION
from house_verify import release
from street_verify import sha
from street_review import check

VIEWS = {"40": ("near", 40), "150": ("wide", 150), "close": ("close", 0)}
FILES = {f"{key}.{ext}" for key in VIEWS for ext in ("mp4", "webp")}


def frames(folder, height):
    if height not in (0, 40, 150):
        raise ValueError(height)
    size = REGION[height][2:] if height else (1280, 720)
    check(folder / "cold.png", (1280, 720))
    if height:
        check(folder / "base.png", (1280, 720))
    paths = [
        folder / f"{(0 if height and i < HIT else i):04}.png" for i in range(COUNT)
    ]
    for path in dict.fromkeys(paths):
        check(path, size)
    return paths


def inspect(path, ffmpeg, pcm):
    ffprobe = Path(ffmpeg).with_name("ffprobe" + Path(ffmpeg).suffix)
    video, sound = json.loads(
        subprocess.check_output(
            [ffprobe, "-v", "error", "-show_streams", "-of", "json", path]
        )
    )["streams"]
    if (
        video["codec_name"] != "h264"
        or (video["width"], video["height"]) != (1280, 720)
        or video["avg_frame_rate"] != f"{FPS}/1"
        or int(video["nb_frames"]) != COUNT
        or sound["codec_name"] != "aac"
        or sound["channels"] != 2
        or int(sound["sample_rate"]) != RATE
        or any(abs(float(s["duration"]) - COUNT / FPS) > 0.002 for s in (video, sound))
    ):
        raise ValueError("Wrong film format " + str(path))
    decode = [ffmpeg, "-v", "error", "-nostdin", "-xerror", "-i", path]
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
    pixels = np.frombuffer(raw, np.uint8).reshape(COUNT, 180, 320).astype("f")
    change = np.abs(pixels[HIT] - pixels[HIT - 1]).max()
    if change < 34 or np.mean(np.abs(pixels[-1] - pixels[HIT - 1])) < 0.08:
        raise ValueError("Missing flash or persistent change " + str(path))
    raw = subprocess.check_output([*decode, "-map", "0:a", "-f", "s16le", "-"])
    track = np.frombuffer(raw, "<i2").reshape(-1, 2)[: len(pcm)]
    corr = min(np.corrcoef(a, b)[0, 1] for a, b in zip(track.T, pcm.T, strict=True))
    if not corr > 0.94:
        raise ValueError("Audio drift " + str(path))
    print(
        path.name,
        "peak luma change",
        int(change),
        "minimum audio correlation",
        round(float(corr), 4),
        flush=True,
    )


def match(first, second):
    if first.shape != (360, 640) or second.shape != first.shape:
        raise ValueError("Wrong continuity view")
    delta = np.abs(first.astype("f") - second.astype("f"))
    error = float(delta.mean())
    high = float(np.percentile(delta, 99))
    # Allow codec, denoiser and crop differences, including at thin branches.
    if error > 2 or high > 10:
        raise ValueError("Street reset or camera drift")
    return round(error, 3), high


def continuation(previous, current, ffmpeg):
    def image(path, frame):
        raw = subprocess.check_output(
            [
                ffmpeg,
                "-v",
                "error",
                "-nostdin",
                "-xerror",
                "-i",
                path,
                "-vf",
                f"select=eq(n\\,{frame}),scale=640:360",
                "-frames:v",
                "1",
                "-pix_fmt",
                "gray",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        return np.frombuffer(raw, np.uint8).reshape(360, 640)

    print(
        current.name,
        "mean and p99 luma difference at cut",
        match(image(previous, 191), image(current, 0)),
        flush=True,
    )


def encode_view(root, dest, key, pcm, ffmpeg):
    name, height = VIEWS[key]
    folder = root / name
    seq = frames(folder, height)
    track = dest / (key + ".wav")
    save(track, pcm)
    args = [
        ffmpeg,
        "-nostdin",
        "-v",
        "error",
        "-n",
        "-f",
        "image2pipe",
        "-framerate",
        str(FPS),
        "-vcodec",
        "png",
        "-i",
        "pipe:0",
        "-i",
        track,
    ]
    if height:
        x, y, _, _ = REGION[height]
        # Feather the denoiser transition only at internal borders. The 40 m
        # column rises off the top of the screen and must keep full density.
        v = "min(Y,H-1-Y)" if y else "H-1-Y"
        filt = (
            "[0:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
            f"a='255*clip(min(min(X,W-1-X),{v})/18,0,1)':i=nearest[plate];"
            f"[2:v][plate]overlay={x}:{y}:shortest=1:format=rgb[view]"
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
        ]
    else:
        # The close orbit looks through firelit smoke. Denoise the warm
        # volume without temporal smearing or softening the surrounding grass.
        filt = (
            "[0:v]format=gbrp,split=3[raw][detail][key];"
            "[detail]bilateral=sigmaS=1.75:sigmaR=0.16:planes=7[smooth];"
            "[key]format=yuv444p,extractplanes=v,lut=y='clip((val-138)*9,0,255)',"
            "gblur=sigma=3,format=gbrp[mask];[raw][smooth][mask]maskedmerge[view]"
        )
        args += ["-filter_complex", filt]
    out = dest / (key + ".mp4")
    args += [
        "-map",
        "[view]",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        # Hold the x264 thread count fixed across staging machines.
        "-threads",
        "5",
        "-pix_fmt",
        "yuv420p",
        "-g",
        str(FPS),
        "-crf",
        "17",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        out,
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        with process.stdin as pipe:
            for f in seq:
                pipe.write(f.read_bytes())
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, args)
    inspect(out, ffmpeg, pcm)
    if height:
        continuation(root.parent / "StreetDamage/review" / out.name, out, ffmpeg)
    track.unlink()
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-n",
            "-i",
            folder / "cold.png",
            "-c:v",
            "libwebp",
            "-quality",
            "91",
            dest / (key + ".webp"),
        ],
        check=True,
    )


def encode(root, audio, ffmpeg):
    dest = root / "review"
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    release(root)
    pins(root.parent / "StreetDamage", "street_review.json", {"40.mp4", "150.mp4"})
    bank = read(audio)
    temp = root / ("films-" + uuid4().hex)
    temp.mkdir()

    def discard_empty():
        with suppress(OSError):
            temp.rmdir()

    with ExitStack() as rollback:
        rollback.callback(discard_empty)
        for key in VIEWS:
            for ext in ("wav", "mp4", "webp"):
                rollback.callback((temp / f"{key}.{ext}").unlink, missing_ok=True)
            encode_view(root, temp, key, mix(bank, key == "150"), ffmpeg)
        temp.rename(dest)
        rollback.pop_all()


def pins(folder, manifest, names):
    data = json.loads((HERE / manifest).read_bytes())
    if data.keys() != names or any(
        sha(folder / "review" / name) != pin for name, pin in data.items()
    ):
        raise ValueError("Changed film or still " + str(folder))
    return json.dumps(data, sort_keys=True)


def publish(root):
    site = root.parents[2] / "Art"
    if not (site / "index.html").is_file():
        raise ValueError("Missing main gallery")
    check_cards(root)
    page = (HERE / "house_review.html").read_text(encoding="utf8")
    for token, value in [
        ("__HOUSE__", pins(root, "house_review.json", FILES)),
        (
            "__STREET__",
            pins(
                root.parent / "StreetDamage",
                "street_review.json",
                {"40.mp4", "150.mp4"},
            ),
        ),
        ("__FPS__", str(FPS)),
        ("__LAST__", str(COUNT - 1)),
    ]:
        if page.count(token) != 1:
            raise ValueError(token)
        page = page.replace(token, value)
    dest = site / "house-fire.html"
    temp = None
    try:
        with NamedTemporaryFile(
            dir=site, prefix="house-", suffix=".new", delete=False
        ) as output:
            temp = Path(output.name)
            output.write(page.encode("utf8"))
        temp.replace(dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(dest, sha(dest))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        encode(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 2:
        publish(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("house_review.py HOUSE_ROOT [AUDIO_ROOT FFMPEG]")
