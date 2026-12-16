"""Stage Brodek Vale's landform grade into the shared Content (#933). Plain Python, no editor needed.

  python tools/unreal/stage_vale_grade.py <grade.zip> [<map.json>]

grade.zip is Codex's output of tools/art/court/vale_landform.py (LANDFORM.md): grade.json and grade.rg32f. Both SHA-256 values
are checked before anything is written: the raw file against grade.json, and grade.json's map hash against the map the game
loads (data/maps/brodek_vale/map.json, compared with line endings normalised to LF and to CRLF, the two forms the art
study records in tools/art/court/vale_study.json). The result goes to Content/Environment/Vale/ where
ContentionRelief::LoadStaged reads it. Content/ is not in git.
"""
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MAP = REPO / "data/maps/brodek_vale/map.json"
OUT = REPO / "Content/Environment/Vale"
MAX_RAW = 256 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(zip_path, map_path):
    with zipfile.ZipFile(zip_path) as z:
        names = set(z.namelist())
        if names != {"grade.json", "grade.rg32f"}:
            raise ValueError(f"grade.zip holds {sorted(names)}, expected grade.json and grade.rg32f")
        info_bytes = z.read("grade.json")
        info = json.loads(info_bytes)
        if z.getinfo("grade.rg32f").file_size > MAX_RAW:
            raise ValueError("grade.rg32f is implausibly large")
        raw = z.read("grade.rg32f")
    side, spacing = info["side"], info["spacing_m"]
    if info.get("origin_m") != [0, 0] or info.get("rows") != "+Y" or info.get("columns") != "+X":
        raise ValueError("grade.json is not south-west origin, rows north, columns east")
    if info.get("channels") != ["target_m", "weight"]:
        raise ValueError(f"unexpected channels {info.get('channels')}")
    if not (isinstance(side, int) and 2 <= side <= 8193 and spacing > 0):
        raise ValueError(f"bad side {side} / spacing {spacing}")
    if len(raw) != side * side * 8:
        raise ValueError(f"grade.rg32f is {len(raw)} bytes, {side} x {side} pairs need {side * side * 8}")
    if sha(raw) != info["sha256"]:
        raise ValueError(f"grade.rg32f sha256 {sha(raw)} does not match grade.json {info['sha256']}")
    map_bytes = Path(map_path).read_bytes()
    lf = map_bytes.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    if info["map_sha256"] not in (sha(lf), sha(crlf)):
        raise ValueError(f"grade.json map_sha256 {info['map_sha256']} matches neither LF {sha(lf)} nor CRLF {sha(crlf)} of {map_path}")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("grade.rg32f", raw), ("grade.json", info_bytes)):
        tmp = OUT / (name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, OUT / name)
    print(f"staged {side} x {side} samples of {spacing} m, raw sha256 {info['sha256']}, map sha256 {info['map_sha256']} -> {OUT}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    stage(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else DEFAULT_MAP)
