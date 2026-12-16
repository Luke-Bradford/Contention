"""Private load bed replacements. Never resolve damage or advance a timer here."""

from hashlib import sha256
import json
import os
import re
from pathlib import Path
import sys

STATES = {"scorched": 7, "open": 11, "spent": 22}
LEVELS = ("", "_far")
SLOT = "HaulCover"
UNIT = "adc_logistics"
RECORD = "canopy.json"


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def names():
    return {
        state + suffix: "SM_" + UNIT + "_cover_" + state + suffix
        for state in STATES
        for suffix in LEVELS
    }


def validate(pins):
    rows = pins["meshes"]

    def sha(s):
        return type(s) is str and bool(re.fullmatch("[0-9a-f]{64}", s))

    if (
        pins["unit"] != UNIT
        or pins["presentation_only"] is not True
        or not sha(pins["source"])
        or set(rows) != set(names())
    ):
        raise ValueError("Cover selection")
    fingerprints = set()
    for row in rows.values():
        for attr in ("sha256", "sidecar"):
            stamp = row[attr]
            if not sha(stamp) or stamp in fingerprints:
                raise ValueError("Repeated or missing digest")
            fingerprints.add(stamp)
        for attr in ("triangles", "vertices"):
            n = row[attr]
            if type(n) is not int or n < 1:
                raise ValueError("Invalid mesh count")
    for state in STATES:
        full = rows[state]["triangles"]
        if full > 6000 or 3 * rows[state + "_far"]["triangles"] > full:
            raise ValueError("Cover triangle budget")
    return rows


def selection():
    return json.loads(Path(__file__).with_name(RECORD).read_bytes())


def verify(folder):
    pins = selection()
    records = validate(pins)
    folder = Path(os.path.abspath(folder))
    if folder.is_symlink() or folder.resolve(strict=True) != folder:
        raise ValueError("Linked package")
    wanted = {RECORD}
    for key, name in names().items():
        rec = records[key]
        body = folder / (name + ".fbx")
        info = folder / (name + ".json")
        wanted.update([body.name, info.name])
        if (
            body.is_symlink()
            or info.is_symlink()
            or digest(body) != rec["sha256"]
            or digest(info) != rec["sidecar"]
        ):
            raise ValueError("Changed mesh or sidecar " + name)
        doc = json.loads(info.read_bytes())
        if any(
            doc[k] != val
            for k, val in dict(
                name=name,
                part=key,
                unit=UNIT,
                front="-Y",
                slots=[SLOT],
                units="metres",
                triangles=rec["triangles"],
                sha256=rec["sha256"],
            ).items()
        ):
            raise ValueError("Mesh metadata " + name)
    manifest = folder / RECORD
    if (
        folder.is_symlink()
        or manifest.is_symlink()
        or json.loads(manifest.read_bytes()) != pins
        or {p.name for p in folder.iterdir()} != wanted
    ):
        raise ValueError("Unexpected package contents")
    return pins


if __name__ == "__main__":
    print("Verified", len(verify(Path(sys.argv[1]))["meshes"]), "truck covers")
