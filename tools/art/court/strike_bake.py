"""Produce a matched simulation trace and shoe pressure map for the private west lane."""

from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

from alloy_grade import Grade
from strike_ground import read, verify
from tread_encode import encode
from vale_map_digest import map_digests


def survey(root):
    folder = root.parent / "Organic"
    info = json.loads((folder / "grade.json").read_bytes())
    plan = Path("data/maps/brodek_vale/map.json").read_bytes()
    if (info["map_sha256"] not in map_digests(plan) or info["side"] != 2049
            or info["spacing_m"] != .5 or info["channels"] != ["target_m", "weight"]):
        raise ValueError("Vale grade")
    file = folder / info["file"]
    if file.resolve(strict=True).parent != folder.resolve(strict=True):
        raise ValueError("Expected a local survey")
    data = file.read_bytes()
    if len(data) != 2049**2 * 8 or sha256(data).hexdigest() != info["sha256"]:
        raise ValueError("Changed survey")

    def z(x, y):
        return struct.unpack_from("<f", data, 8 * (round(x * 2) + 2049 * round(y * 2)))[0]

    return Grade((root / "lane.bin").read_bytes(), z, contact=lambda x, y: 0.)


def bake(root, exe, dest):
    grade = survey(root)
    dest.mkdir()
    surface = " ".join(str(grade.height(336 + i / 8, 752 + j / 8))
                       for j in range(513) for i in range(513))
    result = subprocess.run([exe.resolve(strict=True), dest / "mask.rgba"],
                            input=surface, stdout=subprocess.PIPE, check=True, text=True)
    read(result.stdout)
    (dest / "take.txt").write_text(result.stdout, encoding="utf8", newline="\n")
    encode(dest)
    verify(dest)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    bake(root, Path(sys.argv[2]), root / "Passage")
