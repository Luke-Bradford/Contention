"""Build the private atlas independently of the rendering process."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

from strata import ATLAS, atlas, profile
from vale_map_digest import map_digests
from vale_surface import ground as coarse

# Sim coordinates in the #1234 log. Yaws, seeds and slot allocation are fixture choices.
SITES = ((393., 796., .67, 0), (370., 776., -1.1, 63), (373., 797., 3.4, 19),
         (460.3, 828.8, .25, 26))  # Last site is the northern #1116 road probe.


def graded(plan, raw):
    base = coarse(json.loads(plan), lift=0.)

    @lru_cache(maxsize=8192)
    def height(x, y):
        target, weight = unpack_from("<ff", raw, (round(2*x)+2049*round(2*y))*8)
        if weight == 1.:
            return target
        return (1.-weight)*base(x, y) + weight*target

    return height


def samples(ground):
    return tuple(profile(ground, *args) for args in SITES)


def survey(organic):
    rec = json.loads((organic / "grade.json").read_bytes())
    file = organic / rec["file"]
    if (file.name != rec["file"] or file.resolve(strict=True).parent != organic.resolve(strict=True)
            or rec["spacing_m"] != .5 or rec["side"] != 2049 or rec["channels"] != ["target_m", "weight"]):
        raise ValueError("Expected Vale grade")
    raw = file.read_bytes()
    if len(raw) != 2049*2049*8 or sha256(raw).hexdigest() != rec["sha256"]:
        raise ValueError("Grade checksum")

    plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    if rec["map_sha256"] not in map_digests(plan):
        raise ValueError("Expected matching Vale map")
    return graded(plan, raw)


def export(organic, dest):
    from PIL import Image

    data = atlas(samples(survey(organic)))
    dest.mkdir()
    for name, pixels in (("T_Folds", data), ("T_Empty", bytes([128])*len(data))):
        out = dest / (name + ".png")
        Image.frombytes("RGBA", (ATLAS, ATLAS), pixels).save(out)
        with Image.open(out) as im:
            if im.tobytes() != pixels:
                raise ValueError("Changed samples")
        print(name, sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
