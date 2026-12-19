"""Encode sequential Unreal PNGs. The commandlet can leave surplus allocation after IEND."""

from pathlib import Path
import io
import os
import subprocess
import tempfile
import sys

from PIL import Image


def frame_bytes(path):
    # UE can append unused allocation to the end of an otherwise valid image.
    data = path.read_bytes()
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.size not in ((1920, 1080), (2880, 1620)) or im.format != "PNG":
                raise ValueError("Expected a 1920 x 1080 or 2880 x 1620 PNG")
            im.verify()
        # Follow PNG chunk lengths. A match inside compressed IDAT is not an end marker.
        start = 8
        while start + 12 <= len(data):
            length = int.from_bytes(data[start : start + 4], "big")
            if data[start + 4 : start + 8] == b"IEND":
                if not length and data[start + 8 : start + 12] == b"\xaeB\x60\x82":
                    return data[: start + 12]
                break
            start += length + 12
        raise ValueError("Missing or invalid PNG end chunk")
    except (OSError, SyntaxError, ValueError) as exc:
        raise ValueError(f"Invalid frame {path}: {exc}") from exc


def encode(root, folder, h, ff):
    if h not in ("18", "40", "150"):
        raise ValueError("Unknown camera height")
    clip = folder / f"Brew{h}.mp4"
    if clip.exists():
        raise FileExistsError(clip)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        result = Path(tmp) / clip.name
        render(root, folder, h, ff, result)
        # Publish only a completed file, without replacing a concurrent result.
        os.link(result, clip)
    print(clip, clip.stat().st_size, flush=True)


def render(root, folder, h, ff, result):
    command = [
        ff,
        "-nostdin",
        "-xerror",
        "-loglevel",
        "error",
        "-n",
        "-f",
        "image2pipe",
        "-framerate",
        "30",
        "-vcodec",
        "png",
        "-i",
        "pipe:0",
        "-i",
        str(root / f"Brew{h}.wav"),
        "-vf",
        "scale=1920:1080:flags=lanczos,format=yuv420p",
        "-threads",
        "6",
        "-vcodec",
        "libx264",
        "-crf",
        "17",
        "-preset",
        "medium",
        "-g",
        "30",
        "-acodec",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(result),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        size = None
        for n in range(180):
            path = folder / h / f"f{n:04d}.png"
            image = frame_bytes(path)
            # frame_bytes returns the whole verified PNG through IEND.
            # The first eight IHDR payload bytes are width and height.
            if size is not None and size != image[16:24]:
                raise ValueError(f"Mixed capture sizes at {path}")
            size = image[16:24]
            proc.stdin.write(image)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Encoder failed")


if __name__ == "__main__":
    directory, program, *heights = sys.argv[1:]
    for height in heights:
        encode(Path(directory).parent, Path(directory), height, program)
