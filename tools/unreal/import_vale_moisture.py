"""Brodek Vale's ground wetness for the plant pass (#1188). Plain Python (Pillow), no editor, no lock.

  python tools/unreal/import_vale_moisture.py

The art delivery (ground.json and its two PNGs, vale_ground.py) is read from CONTENTION_VALE_GROUND, or by default from
Saved/Court/Organic in the main checkout (found with `git rev-parse --git-common-dir`, so a lane worktree reads the shared one).
Organic stays this tool's default though the ground maps are Furrow's since #1234 (import_vale_ground.py): the trial measured the
ground maps only, and Furrow's wetter substrate would change the plant pass and the skid marks' wetness (#1263).
CONTENTION_REPO overrides the checkout whose map is checked and whose Content/ is written (default: this file's).

Reads the substrate map the Vale ground material draws (import_vale_ground.py; its blue channel is moisture, GROUND.md), checks
it as that importer does (the PNG's SHA-256 against ground.json, ground.json's map_sha256 against the map the game loads, the
channel layout), averages it to one byte per metre (a box mean of 4 x 4 pixels: 1024 x 1024 bytes, the first row the south,
as the PNG) and writes Content/Environment/Vale/moisture.bin (Content is Perforce, never git). AContentionMapView reads it for
the plant pass (ContentionPasture: long grass and regrowth on wet ground), so plants follow the wetness the ground shows.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MAP_FILE = "data/maps/brodek_vale/map.json"
OUT_FILE = "Content/Environment/Vale/moisture.bin"
MAP_M = 1024
PIXELS_PER_M = 4
CHANNELS = ["roughness", "soil", "moisture"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def map_hashes(raw):
    """The map file's hash as it is, with LF and with CRLF line ends (the two forms the art study records; GROUND.md)."""
    lf = raw.replace(b"\r\n", b"\n")
    return {sha(b) for b in (raw, lf, lf.replace(b"\n", b"\r\n"))}


def check_ground(info, substrate_bytes, map_raw):
    """The substrate file name from ground.json, or ValueError: its layout, its hash and the map it was made for."""
    if info.get("channels") != CHANNELS or info.get("origin") != "southwest" or info.get("pixels_per_m") != PIXELS_PER_M:
        raise ValueError(f"unexpected ground.json layout: {info.get('channels')} {info.get('origin')} {info.get('pixels_per_m')}")
    sub = info.get("substrate") or {}
    name = sub.get("file")
    if not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError(f"ground.json substrate file {name!r}: a file name beside ground.json is expected")
    got = sha(substrate_bytes)
    if got != sub.get("sha256"):
        raise ValueError(f"{name}: sha256 {got} does not match ground.json {sub.get('sha256')}")
    if info.get("map_sha256") not in map_hashes(map_raw):
        raise ValueError(f"ground.json map_sha256 {info.get('map_sha256')} is not the map {MAP_FILE}")
    return name


def check_grid(data, size):
    """The 1 m grid's bytes: exactly size * size of them."""
    if len(data) != size * size:
        raise ValueError(f"moisture grid has {len(data)} bytes, expected {size} x {size}")
    return bytes(data)


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def repo():
    """The checkout whose map is checked and whose Content/ is written: CONTENTION_REPO, or the one this file is in."""
    return Path(os.environ.get("CONTENTION_REPO") or Path(__file__).resolve().parents[2])


def delivery():
    """The art delivery folder: CONTENTION_VALE_GROUND, or Saved/Court/Organic in the main checkout (git's common dir)."""
    if os.environ.get("CONTENTION_VALE_GROUND"):
        return Path(os.environ["CONTENTION_VALE_GROUND"])
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=Path(__file__).resolve().parent,
                             capture_output=True, text=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        sys.exit(f"cannot find the main checkout ({e}); set CONTENTION_VALE_GROUND")
    return Path(out.stdout.strip()).parent / "Saved/Court/Organic"


def main():
    root = repo()
    src = delivery()
    info = json.loads((src / "ground.json").read_text(encoding="utf-8"))
    name = (info.get("substrate") or {}).get("file")
    if not isinstance(name, str) or Path(name).name != name:
        sys.exit(f"ground.json substrate file {name!r}: a file name beside ground.json is expected")
    raw = (src / name).read_bytes()
    try:
        check_ground(info, raw, (root / MAP_FILE).read_bytes())
    except ValueError as e:
        sys.exit(str(e))
    from io import BytesIO

    from PIL import Image

    with Image.open(BytesIO(raw)) as im:
        side = MAP_M * PIXELS_PER_M
        if im.size != (side, side) or im.mode not in ("RGB", "RGBA"):
            sys.exit(f"{name}: {im.size} {im.mode}, expected {side} x {side} RGB")
        grid = im.getchannel("B").reduce(PIXELS_PER_M)  # box mean of each 4 x 4 block: one byte a metre
        data = check_grid(grid.tobytes(), MAP_M)
    out = root / OUT_FILE
    write_atomic(out, data)
    print(f"CONTENTION vale moisture: {MAP_M} x {MAP_M} bytes from {name} -> {out} (mean {sum(data) / len(data) / 255:.3f})")


if __name__ == "__main__":
    main()
