"""Verify the two controls and three films. Publish the matched private player."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
import wave
import numpy as np

from street_verify import HERE
from street_timing import BEATS, FPS, FRAMES
from grit_audio import RATE
from grit_kit import check
from grit_movie import source

FILES = {"cover.webp", "40.mp4", "four.mp4", "150.mp4"}


def inspect(root, label, ff, control=False):
    count, seconds = FRAMES, FRAMES // FPS
    length = RATE * seconds
    movie = root / ("review" if control else "light") / (label + ".mp4")
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    video, audio = json.loads(
        subprocess.check_output(
            [probe, "-v", "error", "-show_streams", "-of", "json", movie]
        )
    )["streams"]
    try:
        rate = Fraction(video["avg_frame_rate"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as error:
        raise ValueError("Wrong format " + label) from error
    if (
        video["codec_name"] != "h264"
        or (video["width"], video["height"]) != (1280, 720)
        or int(video["nb_frames"]) != count
        or rate != Fraction(count, seconds)
        or audio["codec_name"] != "aac"
        or int(audio["sample_rate"]) != RATE
        or audio["channels"] != 2
        or any(abs(float(s["duration"]) - seconds) > 0.002 for s in (video, audio))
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
    pixels = np.frombuffer(raw, np.uint8).reshape(count, 360, 640).astype("f")
    if control:
        return pixels
    raw = subprocess.check_output([*decode, "-map", "0:a", "-f", "s16le", "-"])
    stereo = np.frombuffer(raw, "<i2").reshape(-1, 2)[:length]
    with wave.open(str(root / (label + ".wav")), "rb") as src:
        if src.getparams()[:4] != (2, 2, RATE, length):
            raise ValueError("Sound format")
        pcm = np.frombuffer(src.readframes(length), "<i2").reshape(-1, 2)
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


def compare(control, new, far):
    # At 640x360. Stay near the marks and check unmodified footage before contact.
    patches = ((331, 209), (340, 178)) if far else ((359, 266), (382, 175))
    r = 14 if far else 47
    difference = np.abs(control - new)
    before = float(difference[:20].mean())
    if before > 1.3 or difference[:, :, :100].mean() > 1.4:
        raise ValueError("Different camera or start")
    for cue, (x, y) in zip(("road", "verge"), patches, strict=True):
        box = np.s_[:, y - r : y + r, x - r : x + r]
        f = BEATS[cue]
        diff = difference[box]
        flash = float(abs(new[box][f] - new[box][f - 1]).max())
        soon = float(diff[f + 4 : f + 11].mean())
        after = int((diff[-1] > 6).sum())
        print(cue, flash, round(soon, 3), after)
        if flash < 25 or soon < 2 or after < (4 if far else 50):
            raise ValueError("Missing contact, material change or fallout")


def evidence(root, ff):
    from deck_review import read_media
    from slate_encode import rgb

    rgb(root / "light" / "cover.webp", (1280, 720))
    pins = read_media(root / "light", FILES)
    old = source(root)
    for h in ("40", "150"):
        control = inspect(old, h, ff, True)
        for label in ("40", "four") if h == "40" else ("150",):
            compare(control, inspect(root, label, ff), h == "150")
    source(root)
    if pins != read_media(root / "light", FILES):
        raise ValueError("Changed during decode")
    return pins


def page(pins):
    template = (HERE / "grit_review.html").read_text(encoding="utf8")
    if set(pins) != FILES or any(
        template.count(k) != 1 for k in ("__MEDIA__", "__STREET__")
    ):
        raise ValueError("Wrong files or controls")
    control = json.loads((HERE / "street_review.json").read_bytes())
    return (
        template.replace("__MEDIA__", json.dumps(pins, sort_keys=True))
        .replace("__STREET__", json.dumps(control, sort_keys=True))
        .encode()
    )


def gallery(root):
    # Resolve worktree aliases on both sides. Keep the final publication
    # paths direct children of the physical Saved directory.
    root = Path(root).resolve(strict=True)
    repo = HERE.resolve(strict=True).parents[2]
    saved = (
        repo.parent.parent
        if repo.parent.name == "Court" and repo.parent.parent.name == "Saved"
        else repo / "Saved"
    )
    site = saved / "Art"
    if root != saved / "Court/Organic/Grit" or site.resolve() != site:
        raise ValueError("Unexpected release directory")
    for part in ("index.html", "latest.js"):
        if not (site / part).is_file():
            raise ValueError("Missing main gallery")
    return site


def release(root, ff, stage, publish):
    from deck_review import snapshot

    site = gallery(root) if publish else None
    pins = evidence(root, ff)
    content = page(pins)
    record = dict(html=sha256(content).hexdigest(), media=pins)
    if not publish:
        (root / "candidate.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        return
    if record != json.loads((HERE / "grit_review.json").read_bytes()):
        raise ValueError("Unreviewed street film or controls")
    source(root)
    installed = snapshot(root, pins, FILES)
    temp = None
    try:
        with NamedTemporaryFile(dir=site, suffix=".new", delete=False) as out:
            temp = Path(out.name)
            out.write(content)
        reopened = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(HERE / "grit_review.py"),
                "read-media",
                installed,
                stage,
            ],
            timeout=30,
        )
        if json.loads(reopened) != pins:
            raise ValueError("Gallery readback mismatch")
        source(root)
        temp.replace(site / "grit.html")
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    command, path, dep, *args = sys.argv[1:]
    stage = Path(dep).resolve(strict=True)
    sys.path.append(str(stage))
    if command == "read-media":
        from deck_review import read_media

        print(json.dumps(read_media(Path(path), FILES)))
        sys.exit()
    root = Path(path).resolve(strict=True)
    check(root)
    if command in ("verify", "publish"):
        (ff,) = args
        release(root, ff, stage, command == "publish")
    else:
        raise ValueError(command)
