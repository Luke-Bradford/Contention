"""Copy Codex's Brodek Vale planting beside the other Vale assets (#935). Plain Python, no editor, no lock.

  set CONTENTION_VALE_PLANTS=D:/Repos/Contention/Saved/Court/Organic     (plants.json from vale_vegetation.py)
  python tools/unreal/import_vale_plants.py

Checks plants.json's map_sha256 against data/maps/brodek_vale/map.json (as the file is, or with LF or CRLF line ends, the two
forms the art study records; GROUND.md) and that every record has a known kind and positive sizes, then writes
Content/Environment/Vale/plants.json (Content is Perforce, never git). AContentionMapView::BuildValePlants reads it.
"""
import hashlib
import json
import math
import os
import sys
from pathlib import Path

REPO = Path(os.environ.get("CONTENTION_REPO", Path(__file__).resolve().parents[2]))
SRC = Path(os.environ.get("CONTENTION_VALE_PLANTS", "D:/Repos/Contention/Saved/Court/Organic")) / "plants.json"
MAP = REPO / "data/maps/brodek_vale/map.json"
KINDS = {"grass", "rush", "scrub", "fruit", "alder"}
FIELDS = ("x", "y", "yaw", "radius", "height")


def map_hashes():
    raw = MAP.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    return {hashlib.sha256(b).hexdigest() for b in (raw, lf, lf.replace(b"\n", b"\r\n"))}


def main():
    info = json.loads(SRC.read_text(encoding="utf-8"))
    if info.get("map_sha256") not in map_hashes():
        sys.exit(f"{SRC}: map_sha256 {info.get('map_sha256')} is not the hash of {MAP}")
    if not info.get("instances"):
        sys.exit(f"{SRC}: no instances")
    for i, p in enumerate(info["instances"]):
        if p.get("kind") not in KINDS:
            sys.exit(f"plant {i}: unknown kind {p.get('kind')!r}")
        for f in FIELDS:
            if not isinstance(p.get(f), (int, float)) or not math.isfinite(p[f]):
                sys.exit(f"plant {i}: {f} is not a number")
        if p["radius"] <= 0 or p["height"] <= 0:
            sys.exit(f"plant {i}: size is not positive")
    out = REPO / "Content/Environment/Vale/plants.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(SRC.read_bytes())
    print(f"{len(info['instances'])} plants -> {out}")


if __name__ == "__main__":
    main()
