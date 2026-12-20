"""Check both sides of a private comparison before importing either texture pair."""

from hashlib import sha256
import json
from pathlib import Path

from vale_map_digest import map_digests

HERE = Path(__file__).resolve().parent
KEYS = {"albedo": "ValeAlbedo", "substrate": "ValeSubstrate"}


def textures(folder, release, wanted):
    record = json.loads((folder / "ground.json").read_bytes())
    if record != json.loads(release.read_bytes()) or record["map_sha256"] not in wanted:
        raise ValueError("Mismatched " + release.name)
    files = {}
    for k in KEYS:
        row = record[k]
        source = folder / row["file"]
        if source.name != row["file"] or source.resolve(strict=True).parent != folder.resolve(strict=True):
            raise ValueError("Outside package " + k)
        if sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Mismatched " + k)
        files[k] = source, "T_Trial_" + k + "_" + row["sha256"][:16]
    return files


def pair(original, revised, *, repo=HERE.parents[2]):
    """Check the map from the source worktree, independent of the private kit locations."""
    wanted = map_digests((repo / "data/maps/brodek_vale/map.json").read_bytes())
    return (textures(original, HERE / "furrow_release.json", wanted),
            textures(revised, HERE / "silt_release.json", wanted))
