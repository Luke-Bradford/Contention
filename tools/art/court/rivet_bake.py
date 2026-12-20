"""Build or verify the contact record. Only the offline study uses these observations."""

from hashlib import sha256
import json
from math import cos, floor, isfinite, radians, sin
from pathlib import Path
import subprocess
import sys

from alloy_grade import Grade
from strike_bake import survey
from strike_ground import compression, verify
from tread_grade import fit

HERE = Path(__file__).resolve().parent
RELEASE = json.loads((HERE / "rivet_release.json").read_bytes())
DIGEST = RELEASE["sha256"]["rivet.txt"]
# #1235, mode1_40/tread.log. Displayed launch XY in map metres and
# Ardent contact relative to the carrier, in cm. The log rounds both.
OBSERVED = ((108, 359.7, 940.3, -15, -198, 118), (111, 398.5, 939.1, 33, -180, 118))


def check_models(content):
    for key, value in RELEASE["source_content_sha256"].items():
        if sha256((content / key).read_bytes()).hexdigest() != value:
            raise ValueError("Changed carrier " + key)


def check_sources(folder):
    for kit, manifest, keys in (
        ("Steel907", "steel_release", ["Mesh/adc_mbt_" + x + ".raw" for x in ("Hull", "Turret", "Gun")]),
        ("Spur916Kit", "spur_release", ["Deep.raw", "Lift.raw", "Fold.raw", "spur_shape.h"]),
        ("ArdentDamage916", "ardent_damage", ["ardent_shape.h"]),
        ("Patina907", "patina_release", ["patina_map.h"]),
    ):
        files = json.loads((HERE / (manifest + ".json")).read_bytes())
        pins = files.get("sha256", files)
        for name in keys:
            if sha256((folder / kit / name).read_bytes()).hexdigest() != pins[name]:
                raise ValueError(f"Changed {kit}/{name}")


def basis(yaw, pitch, roll):
    a, p, r = map(radians, (yaw, pitch, roll))
    s, c = sin(a), cos(a)
    sp, cp = sin(p), cos(p)
    sr, cr = sin(r), cos(r)
    return [cp*c, cp*s, sp, sr*sp*c-cr*s, sr*sp*s+cr*c, -sr*cp, -(cr*sp*c+sr*s), c*sr-cr*sp*s, cr*cp]


def solve(root, exe):
    check_sources(root.parent)
    poses, launches, mask, _ = verify(root / "Passage")
    base = survey(root)
    grade = Grade(base.raw, base.z, contact=lambda x, y: compression(mask, x, y))
    x, y, a = poses[1216][:3]
    if poses[1200][:4] != poses[1216][:4]:
        raise ValueError("Expected a stopped vehicle")
    bed = fit(grade.height, x, y, a)
    origin = bed.height + bed.low + .0175
    values = basis(*bed.rotation(a))
    for shooter, ex, ey, *target in OBSERVED:
        tick, east, north = launches[1216, shooter, 9]
        if tick != 1200 or abs(east-ex) > 2 or abs(north-ey) > 2:
            raise ValueError("Observed muzzle no longer near the recorded launch")
        # 1.18 m is an approximation. Direction is recomputed on the local grade.
        values.extend([(ex-x)*100, (y-ey)*100, (grade.z(ex, ey)+1.18-origin)*100, *target])
    xo, yo = floor(x)-11, floor(y)-11
    values.extend((grade.height(xo+i/8, yo+j/8)-origin)*100 for j in range(177) for i in range(177))
    values.extend([(x-xo)*100, (y-yo)*100])
    text = subprocess.run([exe], input=" ".join(map(str, values)), stdout=subprocess.PIPE,
                          text=True, check=True).stdout
    read(text)
    with (root / "rivet.txt").open("x", encoding="ascii", newline="\n") as file:
        file.write(text)


def read(text):
    if sha256(text.encode("ascii")).hexdigest() != DIGEST:
        raise ValueError("Recheck the landing against both battle hits")
    frames, sparks, soil, hits = {}, {}, {}, []
    paint = plate = ()
    rest = -1
    for line in text.splitlines():
        key, *data = line.split()
        if len(data) != {"hit": 7, "paint": 32, "plate": 6, "frame": 41,
                         "rest": 1, "spark": 20, "soil": 14}.get(key):
            raise ValueError("Unexpected field count for " + key)
        parts = tuple(map(float, data))
        if not all(map(isfinite, parts)):
            raise ValueError("Non-finite sample")
        if key == "hit":
            hits.append(parts)
        elif key == "paint":
            paint = parts
        elif key == "plate":
            plate = parts
        elif key == "frame":
            frames[int(data[0])] = parts[1:]
        elif key == "rest":
            rest = int(data[0])
        elif key in ("spark", "soil"):
            group = sparks if key == "spark" else soil
            group.setdefault(int(data[0]), []).append(parts[1:])
    if (rest < 0 or [h[0] for h in hits] != [3, -1] or len(paint) != 32 or min(paint[3], paint[11]) <= 0
            or len(plate) != 6 or plate[1] != 2 or list(frames) != list(range(rest+1))
            or len(sparks.get(0, ())) != 2 or not (sparks.keys() | soil.keys()) <= frames.keys()
            or any(frames[t][36] <= 75 for t in soil)):
        raise ValueError("Unexpected replay state")
    return frames, sparks, soil, paint, plate, hits


if __name__ == "__main__":
    solve(Path(sys.argv[1]), Path(sys.argv[2]))
