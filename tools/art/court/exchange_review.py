"""Encode the four private films. Only a fully pinned release can become a gallery page."""

from contextlib import ExitStack, suppress
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

from cab_review import COLD, HOT, check_assets, hashes
from exchange_audio import mix, read_bank, write, RATE
from exchange_check import HERE, digest, load_cues
from exchange_timing import COUNT, DIVERGE, FPS, REGION, TAKES

SIZES = (40, 150)
FILMS = {f"{take}{h}.mp4" for h in SIZES for take in TAKES}
CLOSE = "cd14938231c0d6fb58db1ca4d08fe2bf8f29971d38739c2a7686dfa02ca7afcc"


def check_image(path, size):
    from PIL import Image

    with Image.open(path) as im:
        if im.format != "PNG" or im.size != size:
            raise ValueError(f"Wrong camera frame {path}")
        im.verify()


def frames(root, take, height):
    if take not in TAKES or height not in SIZES:
        raise ValueError("Unknown comparison")
    if height == 150:
        check_image(root / "stopped150/wide.png", (1280, 720))
    paths = []
    for idx in range(COUNT):
        variant = "stopped" if idx < DIVERGE else take
        frame = root / f"{variant}{height}" / f"{idx:04}.png"
        check_image(frame, (1280, 720) if height == 40 else REGION[2:])
        paths.append(frame)
    return paths


def inspect(path, ffmpeg, count=COUNT):
    ffprobe = Path(ffmpeg).with_name("ffprobe" + Path(ffmpeg).suffix)
    data = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_streams", "-of", "json", path]
    )
    video, sound = json.loads(data)["streams"]
    if (
        video["codec_name"] != "h264"
        or [video["width"], video["height"]] != [1280, 720]
        or video["avg_frame_rate"] != f"{FPS}/1"
        or int(video["nb_frames"]) != count
        or sound["codec_name"] != "aac"
        or sound["channels"] != 2
        or int(sound["sample_rate"]) != RATE
        or any(abs(float(s["duration"]) - count / FPS) > 0.002 for s in [video, sound])
    ):
        raise ValueError("Mismatched tracks " + str(path))
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-loglevel",
            "error",
            "-xerror",
            "-i",
            path,
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def film(root, ffmpeg, track, dest, take, height):
    files = frames(root, take, height)
    plate = (root / "stopped150/wide.png", *REGION[:2]) if height == 150 else None
    encode_frames(files, ffmpeg, track, dest, plate)


def encode_frames(files, ffmpeg, track, dest, plate):
    args = [
        ffmpeg,
        "-nostdin",
        "-loglevel",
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
    stream = "0:v"
    if plate is not None:
        background, x, y = plate
        args += [
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-i",
            background,
            "-filter_complex",
            # Cycles denoises a cropped frame differently at its boundary.
            # Feather only the static surroundings, well outside all moving geometry.
            "[0:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
            "a='255*clip(min(min(X,W-1-X),min(Y,H-1-Y))/18,0,1)':i=nearest[plate];"
            f"[2:v][plate]overlay={x}:{y}:shortest=1:format=rgb[view]",
        ]
        stream = "[view]"
    args += [
        "-map",
        stream,
        "-map",
        "1:a",
        "-c:v",
        "libx264",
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
        dest,
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        with process.stdin as pipe:
            for frame in files:
                pipe.write(frame.read_bytes())
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, args)
    inspect(dest, ffmpeg, len(files))


def check_inputs(root):
    pins = json.loads((HERE / "exchange_takes.json").read_bytes())
    for name, expected in pins["stage"].items():
        if digest(root.parents[1] / name) != expected:
            raise ValueError("Changed input " + name)
    check_assets(root.parent / "CabFire")
    return load_cues(root)


def encode(root, work, ffmpeg):
    dest = root / "review"
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    cues = check_inputs(root)
    bank = read_bank(work)
    folder = root / ("encode-" + uuid4().hex)
    folder.mkdir()

    def discard_empty():
        with suppress(OSError):
            folder.rmdir()

    with ExitStack() as rollback:
        rollback.callback(discard_empty)
        for height in SIZES:
            for take in TAKES:
                track = folder / (take + str(height) + ".wav")
                out = folder / (take + str(height) + ".mp4")
                rollback.callback(track.unlink, missing_ok=True)
                rollback.callback(out.unlink, missing_ok=True)
                write(track, mix(cues[take], bank, height))
                film(root, ffmpeg, track, out, take, height)
                track.unlink()
        # Reserve the output directory without replacing a concurrent release.
        # Keep rollback confined to our files if publishing is interrupted.
        dest.mkdir()

        def remove_release():
            with suppress(OSError):
                dest.rmdir()

        rollback.callback(remove_release)
        for name in sorted(FILMS):
            output = dest / name
            with output.open("xb") as f:
                rollback.callback(output.unlink, missing_ok=True)
                f.write((folder / name).read_bytes())
            (folder / name).unlink()
        folder.rmdir()
        rollback.pop_all()


def publish(root):
    if root.parts[-3:] != ("Court", "Organic", "Exchange"):
        raise ValueError("Expected the Exchange release directory")
    site = root.parents[2] / "Art"
    if site.resolve() != site or not (site / "index.html").is_file():
        raise ValueError("Build the local gallery first")
    check_inputs(root)
    if digest(site / "cab-fire.html") != CLOSE:
        raise ValueError("Expected the original close study")
    for directory, names, pins in (
        ("CabFire", HOT, "cab_review"),
        ("Bodywork", COLD, "bodywork_review"),
    ):
        if hashes(root.parent / directory / "review", names) != json.loads(
            (HERE / (pins + ".json")).read_bytes()
        ):
            raise ValueError("Missing detail media")
    media = hashes(root / "review", FILMS)
    if media != json.loads((HERE / "exchange_review.json").read_bytes()):
        raise ValueError("Unknown film revision")
    page = (HERE / "exchange_review.html").read_text(encoding="utf8")
    for marker, value in [
        ("__MEDIA__", json.dumps(media, sort_keys=True)),
        ("__FPS__", str(FPS)),
        ("__COUNT__", str(COUNT)),
    ]:
        if page.count(marker) != 1:
            raise ValueError("Broken review template")
        page = page.replace(marker, value)
    target = site / "exchange.html"
    temporary = None
    try:
        with NamedTemporaryFile(
            dir=site, prefix="exchange-", suffix=".new", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(page.encode("utf8"))
        temporary.replace(target)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(target, digest(target))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        encode(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 2:
        publish(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("exchange_review.py EXCHANGE [WORK FFMPEG]")
