"""Encode sequential Unreal PNGs. The commandlet can leave surplus allocation after IEND."""

from pathlib import Path
import subprocess
import sys

from PIL import Image


def encode(root, folder, h, ff):
    clip = folder / f"Brew{h}.mp4"
    if clip.exists():
        raise FileExistsError(clip)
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
        str(clip),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for n in range(180):
            path = folder / h / f"f{n:04d}.png"
            with Image.open(path) as im:
                if im.size != (2880, 1620) or im.format != "PNG":
                    raise ValueError(path)
                im.verify()
            data = path.read_bytes()
            end = data.index(b"\x00\x00\x00\x00IEND\xaeB\x60\x82") + 12
            proc.stdin.write(data[:end])
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Encoder failed")
    print(clip, clip.stat().st_size, flush=True)


if __name__ == "__main__":
    directory, program, *heights = sys.argv[1:]
    for height in heights:
        encode(Path(directory).parent, Path(directory), height, program)
