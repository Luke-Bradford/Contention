"""Decode the exact staging clips, pin their bytes and publish only a checked set."""

import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4
import wave
import numpy as np
from PIL import Image

from deck_check import verify
from deck_film import RATE, LENGTH, FILES as MOVIES
from deck_draw import VIEWS, LOOKS, COUNT, SECONDS
from deck_fire import WIDTH, HEIGHT, HERE, digest

COVER = "impact.webp"
FILES = MOVIES | {COVER}
LINK = "wreck-fire.html"


def inspect(root, label, ff):
    movie = root / "light" / (label + ".mp4")
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    video, audio = json.loads(
        subprocess.check_output(
            [probe, "-v", "error", "-show_streams", "-of", "json", movie]
        )
    )["streams"]
    if (
        video["codec_name"] != "h264"
        or (video["width"], video["height"]) != (WIDTH, HEIGHT)
        or int(video["nb_frames"]) != COUNT
        or video["avg_frame_rate"] != f"{COUNT}/{SECONDS}"
        or audio["codec_name"] != "aac"
        or int(audio["sample_rate"]) != RATE
        or audio["channels"] != 2
        or any(abs(float(s["duration"]) - SECONDS) > 0.002 for s in (video, audio))
    ):
        raise ValueError("Wrong format " + label)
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
    pixels = np.frombuffer(raw, np.uint8).reshape(COUNT, 360, 640).astype("f")
    raw = subprocess.check_output([*decode, "-map", "0:a", "-f", "s16le", "-"])
    stereo = np.frombuffer(raw, "<i2").reshape(-1, 2)[:LENGTH]
    with wave.open(str(root / (label + ".wav")), "rb") as src:
        if src.getparams()[:4] != (2, 2, RATE, LENGTH):
            raise ValueError("Sound format")
        pcm = np.frombuffer(src.readframes(LENGTH), "<i2").reshape(-1, 2)
    corr = [
        float(np.corrcoef(a, b)[0, 1]) for a, b in zip(pcm.T, stereo.T, strict=True)
    ]
    if (
        not all(v > 0.94 for v in corr)
        or stereo.std() < 100
        or np.array_equal(stereo[:, 0], stereo[:, 1])
    ):
        raise ValueError("Audio mismatch")
    print(label, "min stereo correlation", round(min(corr), 4))
    return pixels


def compare(a, b):
    # Test at the projected hull and in a control strip left of the smoke.
    hull = np.s_[:, 139:191, 297:344]
    still = abs(a[:, :, :120] - b[:, :, :120]).mean()
    changed = abs(a[hull] - b[hull]).mean()
    steps = [abs(np.diff(frames[hull], axis=0)).max(axis=(1, 2)) for frames in [a, b]]
    if still > 1.35 or changed < 1 or min(seq.min() for seq in steps) < 4:
        raise ValueError(
            f"Check camera or animation {still} {changed} {[x.min() for x in steps]}"
        )
    print(
        "static / hull mean difference",
        round(float(still), 3),
        round(float(changed), 3),
    )


def cover(root, ff):
    folder = root / "light"
    subprocess.run(
        [
            ff,
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-ss",
            "2.28",
            "-i",
            folder / "day40_new.mp4",
            "-vf",
            "scale=1280:720",
            "-frames:v",
            "1",
            "-c:v",
            "libwebp",
            "-quality",
            "82",
            folder / COVER,
        ],
        check=True,
    )


def evidence(root, ff):
    verify(root / "Kit")
    pins = read_media(root / "light")
    for view in VIEWS:
        compare(*(inspect(root, view + "_" + take, ff) for take in LOOKS))
    with Image.open(root / "light" / COVER) as image:
        if image.format != "WEBP" or image.size != (1280, 720):
            raise ValueError("Wrong cover")
        image.load()
    return pins


def page(pins):
    if (
        set(pins) != FILES
        or not all(
            isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v)
            for v in pins.values()
        )
        or len(set(pins.values())) != len(FILES)
    ):
        raise ValueError("Incomplete review")
    html = (HERE / "deck_review.html").read_text(encoding="utf8")
    if html.count("__MEDIA__") != 1:
        raise ValueError("Wrong template")
    return html.replace(
        "__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":"))
    ).encode()


def gallery(root):
    repo = HERE.parents[2]
    saved = (
        repo.parent.parent
        if repo.parent.name == "Court" and repo.parent.parent.name == "Saved"
        else repo / "Saved"
    )
    site = saved / "Art"
    if root.resolve() != saved / "Court/Organic/WreckFire" or site.resolve() != site:
        raise ValueError("Unexpected release directory")
    if not all((site / item).is_file() for item in ("index.html", "latest.js")):
        raise ValueError("Missing main gallery")
    return site


def read_media(folder):
    # Canonicalise caller aliases at entry. Keep the final review directory
    # and its files direct children for the gallery's no-links policy.
    if sys.version_info < (3, 12):
        raise RuntimeError("Gallery media checks require Python 3.12 or newer")
    if folder.is_symlink() or folder.is_junction():
        raise ValueError("Linked release")
    if {entry.name for entry in folder.iterdir()} != FILES:
        raise ValueError("Unexpected release contents")
    pins = {}
    for name in sorted(FILES):
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Not regular media: {name}")
        pins[name] = digest(path)
    return pins


def check_snapshot(folder, pins):
    if read_media(folder) != pins:
        raise ValueError("Changed release media")


def check_reader(folder, pins):
    # This checks reopening as the publisher only. The gallery account
    # needs a separate manual refresh as described in WRECK_FIRE.md.
    try:
        raw = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(HERE / "deck_review.py"),
                "read-media",
                str(folder),
            ],
            timeout=30,
        )
        refreshed = json.loads(raw)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(
            f"Media check timed out after 30 seconds in {folder}"
        ) from error
    except (subprocess.CalledProcessError, OSError) as error:
        raise RuntimeError(f"Fresh process could not read media at {folder}") from error
    except ValueError as error:
        raise RuntimeError(
            f"Invalid JSON from gallery media check for {folder}"
        ) from error
    if refreshed != pins:
        raise ValueError("Refresh saw different media")


def snapshot(root, pins):
    # The player and gallery share one write-once copy. Never point playback
    # at the encoder's work directory or replace an earlier private release.
    root = root.resolve(strict=True)
    dest = root / "review"
    if not dest.exists():
        # Create beside the release. On Windows a child moved out of a
        # TemporaryDirectory can keep its owner-only ACL and vanish on refresh.
        stage = root / ("stage-" + uuid4().hex)
        stage.mkdir()
        try:
            for name in sorted(FILES):
                (stage / name).write_bytes((root / "light" / name).read_bytes())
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
        finally:
            if stage.exists():
                for name in FILES:
                    (stage / name).unlink(missing_ok=True)
                stage.rmdir()
    check_snapshot(dest, pins)
    return dest


def release(root, ff, publish):
    from hashlib import sha256

    if publish:
        site = gallery(root)
    pins = evidence(root, ff)
    content = page(pins)
    record = dict(html=sha256(content).hexdigest(), media=pins)
    if not publish:
        (root / "candidate.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        return
    if record != json.loads((HERE / "deck_review.json").read_bytes()):
        raise ValueError("Not reviewed")
    published = snapshot(root, pins)
    temp = None
    try:
        with NamedTemporaryFile(dir=site, suffix=".new", delete=False) as out:
            temp = Path(out.name)
            out.write(content)
        check_reader(published, pins)
        temp.replace(site / LINK)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["read-media"]:
        (folder,) = sys.argv[2:]
        print(json.dumps(read_media(Path(folder))))
        sys.exit(0)
    command, folder, exe = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    if command == "cover":
        cover(root, exe)
    elif command in ("verify", "publish"):
        release(root, exe, command == "publish")
    else:
        raise ValueError(command)
