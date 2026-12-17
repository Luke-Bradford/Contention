"""Decode both films and install a reviewed set for the private art gallery."""

import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
import numpy as np

from house_clock import HERE
from slate_clock import COUNT, CUES, FPS, REGIONS
from slate_encode import FILES, STILLS, encode, rgb
from slate_verify import check


def evidence(root, ff):
    from deck_review import inspect, read_media

    folder = root / "light"
    pins = read_media(folder, FILES)
    rgb(folder / "cover.webp", (1280, 720))
    for h in REGIONS:
        movie = root / f"movie{h}"
        static = root / f"final{h}"
        first, second = (
            json.loads((d / "pose.json").read_bytes()) for d in (movie, static)
        )
        if any(
            first[k] != second[k] for k in ("matrix", "lens", "eye", "height", "sky")
        ):
            raise ValueError("Mismatched cameras")
        old, new, cold = [rgb(folder / f"{s}{h}.webp").astype("f") for s in STILLS]
        x, y, w, ht = REGIONS[h]
        house = np.s_[y : y + ht, x : x + w]
        for a, b in ((old, new), (new, cold)):
            change = np.abs(a[house] - b[house]).mean()
            print(h, "still change", round(float(change), 3))
            if change < 0.25:
                raise ValueError("Missing still change")
        if abs(old[:, :220] - new[:, :220]).mean() > 1:
            raise ValueError("Background mismatch")
        pixels = inspect(root, str(h), ff, count=COUNT, seconds=COUNT // FPS)
        # Probe over the house at the downsampled video size. Compare to a
        # static strip outside the contact flashes, including the final plume.
        left, top, right, bottom = (
            (195, 68, 378, 234) if h == 40 else (268, 129, 340, 199)
        )
        roi = pixels[:, top:bottom, left:right]
        changes = np.abs(np.diff(roi, axis=0))
        hits = [float(changes[i - 1].max()) for i in CUES[::2]]
        drops = [float(changes[i + 1 : i + 22].mean()) for i in CUES[1:]]
        smoke = float(changes[-24:].mean())
        still = float(abs(pixels[-1, :, :95] - pixels[0, :, :95]).mean())
        print(h, "flashes, falls, late motion, background", hits, drops, smoke, still)
        if min(hits) < 35 or min(drops) < 0.5 or smoke < 0.25 or still > 1.5:
            raise ValueError("Check camera or timing")
    if pins != read_media(folder, FILES):
        raise ValueError("Media changed during decode")
    return pins


def page(pins):
    template = (HERE / "slate_review.html").read_text(encoding="utf8")
    if set(pins) != FILES or template.count("__MEDIA__") != 1:
        raise ValueError("Unexpected review template or media")
    return template.replace("__MEDIA__", json.dumps(pins, sort_keys=True)).encode()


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
    if root != saved / "Court/Organic/Slate" or site.resolve() != site:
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
    if record != json.loads((HERE / "slate_review.json").read_bytes()):
        raise ValueError("Unreviewed roof film or controls")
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
                str(HERE / "slate_review.py"),
                "read-media",
                installed,
                stage,
            ],
            timeout=30,
        )
        if json.loads(reopened) != pins:
            raise ValueError("Gallery readback mismatch")
        temp.replace(site / "roof.html")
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
    if command == "encode":
        ff, audio, height = args
        encode(root, int(height), Path(audio), ff)
    elif command in ("verify", "publish"):
        (ff,) = args
        release(root, ff, stage, command == "publish")
    else:
        raise ValueError(command)
