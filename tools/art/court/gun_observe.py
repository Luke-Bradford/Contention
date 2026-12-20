"""Re-run the two sim observations, checking the actual barrel direction on every tick."""

from dataclasses import dataclass
from hashlib import sha256
import json
from math import asin, atan2, degrees, dist, isfinite
from pathlib import Path
import subprocess
import sys

from muzzle import barrel


@dataclass(frozen=True)
class State:
    seed: int
    tick: int
    x: float
    y: float
    hull: float
    aim: float
    stopped: int
    lost: int
    age: float
    shot: int
    enemy_alive: int
    correction: float
    pitch: float
    jam: float
    axis: tuple
    stroke: float


def verify(folder, wanted):
    """Check both delivered files before importing the field or placing its instances."""
    expected = json.loads(Path(__file__).with_name("gun_release.json").read_bytes())
    image = folder / "Ruts.png"
    record = folder / "ruts.json"
    raw = record.read_bytes()
    digest = sha256(image.read_bytes()).hexdigest()
    if {"ruts.json": sha256(raw).hexdigest(), "Ruts.png": digest} != expected:
        raise ValueError("Unreviewed track or verge")
    data = json.loads(raw)
    if digest != data["sha256"] or data["map_sha256"] not in wanted:
        raise ValueError("Mismatched track")
    return data["plants"], image, digest


def observe(exe):
    lines = []
    for stopped in (False, True):
        a, b = barrel("adc_mbt", stopped, 0.0)
        lines.append(" ".join(str(y - x) for x, y in zip(a, b)))
    result = subprocess.run(
        [str(exe.resolve(strict=True))], cwd=Path(__file__).resolve().parents[3], timeout=60,
        input="\n".join(lines) + "\n", text=True, capture_output=True, check=True,
    )
    try:
        read(result.stdout)
    except ValueError as error:
        if result.stderr.strip():
            raise ValueError(f"{error} ({result.stderr.strip()})") from error
        raise
    return result.stdout


def read(text):
    groups = {4: [], 5: []}
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        if len(fields) != 18:
            raise ValueError(f"Expected 18 fields at observation {number}")
        try:
            values = [int(f) if i in (0, 1, 6, 7, 9, 10) else float(f) for i, f in enumerate(fields)]
        except ValueError as error:
            raise ValueError(f"Invalid number at observation {number}") from error
        if not all(isfinite(value) for value in values if isinstance(value, float)):
            raise ValueError(f"Non-finite value at observation {number}")
        row = State(*values[:14], tuple(values[14:17]), values[17])
        group = groups.get(row.seed)
        if (group is None or row.tick != len(group) + 1 or row.tick > 600
                or not -180 <= row.aim <= 180 or not -180 <= row.hull <= 180
                or abs(row.correction) > 20 or abs(row.pitch) > 25
                or (group and (row.x, row.y, row.hull) != (group[0].x, group[0].y, group[0].hull))
                or not (367 < row.x < 373 and 786 < row.y < 792)
                or (row.stopped, row.lost) != ((1, 0) if row.seed == 4 else (0, 1))
                or row.shot != int(row.seed == 4 and row.tick == 45)
                or row.enemy_alive != int(row.seed == 5 or row.tick < 45)
                or (row.lost and row.shot) or abs(row.age - row.lost * (row.tick - 1) / 20) > 1e-7):
            raise ValueError("Unexpected deployment, outcome or tick")
        a, b = barrel("adc_mbt", bool(row.stopped), row.pitch)
        axis = [(y - x) / dist(a, b) for x, y in zip(a, b)]
        since = (row.tick - 45) / 20 if row.seed == 4 else -1
        t = max(0., min(since / 0.10, (0.65 - since) / 0.55))
        u = min(1., row.age / 0.48)
        if (abs(row.jam - u * u * (3 - 2 * u)) > 1e-7
                or abs(row.stroke - (0.52 * row.jam + 0.36 * t * t * (3 - 2 * t))) > 1e-7
                or dist(axis, row.axis) > 1e-7 or abs(row.correction + degrees(atan2(axis[1], axis[0]))) > 1e-7
                or abs(degrees(asin(axis[2])) + row.jam * 6.5) > 1e-7
                or not 0 <= row.jam <= row.lost or (group and row.jam < group[-1].jam)):
            raise ValueError("Gun left the commanded bearing or depression")
        group.append(row)
    armed, disabled = groups.values()
    # Require the full pair observed on 2845f75f, including 16 ticks after firing.
    if len(armed) != 61 or len(disabled) != 342:
        raise ValueError("Incomplete observation")
    return armed, disabled


if __name__ == "__main__":
    sys.stdout.write(observe(Path(sys.argv[1])))
