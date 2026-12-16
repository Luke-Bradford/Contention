"""Build both private 8 second films before linking a page in the gallery."""

import json
from pathlib import Path
from subprocess import Popen, run, CalledProcessError, PIPE
import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile
from contextlib import ExitStack, suppress
from uuid import uuid4

from street_audio import save_audio
from street_timing import FPS, FRAMES, REGION, plate
from street_verify import HERE, sha, verify


def check(path, size):
    from PIL import Image

    with Image.open(path) as image:
        if image.format != "PNG" or image.size != size:
            raise ValueError("Wrong plate " + str(path))
        image.verify()


def sequence(folder, height):
    if height not in (40, 150):
        raise ValueError(height)
    size = (1280, 720) if height == 40 else REGION[2:]
    if height == 150:
        check(folder / "wide.png", (1280, 720))
    paths = [folder / f"{plate(i):04}.png" for i in range(FRAMES)]
    for path in dict.fromkeys(paths):
        check(path, size)
    return paths


def movie(root, dest, height, sound, ffmpeg):
    folder = root / f"view{height}"
    frames = sequence(folder, height)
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
        sound,
    ]
    stream = "0:v"
    if height == 150:
        x, y, _, _ = REGION
        args += [
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-i",
            folder / "wide.png",
            "-filter_complex",
            f"[2:v][0:v]overlay={x}:{y}:shortest=1:format=rgb[out]",
        ]
        stream = "[out]"
    path = dest / f"{height}.mp4"
    if path.exists():
        raise FileExistsError(path)
    args += [
        "-map",
        stream,
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "5",
        "-crf",
        "17",
        "-g",
        "24",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        path,
    ]
    with Popen(args, stdin=PIPE) as proc:
        with proc.stdin as pipe:
            for frame in frames:
                pipe.write(frame.read_bytes())
        if proc.wait():
            raise CalledProcessError(proc.returncode, args)
    decoded = run(
        [
            ffmpeg,
            "-progress",
            "pipe:1",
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
        stdout=PIPE,
        text=True,
    )
    count = [
        int(line.split("=")[1])
        for line in decoded.stdout.splitlines()
        if line.startswith("frame=")
    ]
    if not count or count[-1] != FRAMES:
        raise ValueError("Incomplete review film " + str(path))


def encode(root, audio, ffmpeg):
    verify(root)
    dest = root / "review"
    if dest.exists():
        raise FileExistsError(dest)
    # Only install a complete, decodable pair. Leave any older release alone.
    # Windows protects TemporaryDirectory with a private ACL. Inherit
    # the gallery's media permissions for the published movie directory.
    with TemporaryDirectory(dir=root) as tmp, ExitStack() as rollback:
        track = Path(tmp) / "mix.wav"
        save_audio(audio, track)
        stage = root / ("films-" + uuid4().hex)
        stage.mkdir()

        def discard_empty():
            with suppress(OSError):
                stage.rmdir()

        rollback.callback(discard_empty)
        for height in (40, 150):
            rollback.callback((stage / f"{height}.mp4").unlink, missing_ok=True)
            movie(root, stage, height, track, ffmpeg)
        stage.rename(dest)
        rollback.pop_all()


def publish(root):
    site = root.parents[2] / "Art"
    if not (site / "index.html").is_file():
        raise ValueError("Build the main gallery first")
    verify(root)
    pins = {fn: sha(root / "review" / fn) for fn in ("40.mp4", "150.mp4")}
    if pins != json.loads((HERE / "street_review.json").read_bytes()):
        raise ValueError("Changed review media")
    template = (HERE / "street_review.html").read_text(encoding="utf8")
    if (
        template.count("__MEDIA__") != 1
        or template.count("__FPS__") != 1
        or template.count("__AFTER__") != 2
    ):
        raise ValueError("Wrong template")
    page = (
        template.replace("__MEDIA__", json.dumps(pins, sort_keys=True))
        .replace("__FPS__", str(FPS))
        .replace("__AFTER__", str(FRAMES - 2))
    )
    path = site / "street-damage.html"
    temp = None
    try:
        with NamedTemporaryFile(
            dir=site, prefix="street-", suffix=".new", delete=False
        ) as out:
            temp = Path(out.name)
            out.write(page.encode("utf8"))
        temp.replace(path)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(path, sha(path))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        encode(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 2:
        publish(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("street_review.py STREET_DAMAGE_ROOT [AUDIO_ROOT FFMPEG]")
