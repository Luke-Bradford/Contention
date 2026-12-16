"""Reject stale parent, wear, damage, reduction or loose geometry before review."""

from pathlib import Path
import json
import sys

from house_clock import CONTACT, FPS, HERE, PIECES
from street_verify import PARENT, sha, verify as street

STATES = ("LeftBay", "BothBays", "BothRoof")


def pinned(folder, name):
    expected = json.loads((HERE / name).read_bytes())
    if json.loads((folder / name).read_bytes()) != expected:
        raise ValueError("Wrong release " + name)
    return expected


def payload(folder, record):
    name = record["name"]
    if (
        record["triangles"] < 1
        or record["units"] != "metres"
        or record["plot"] != "west_6"
        or record["slots"][-1] != "ValeFracture"
        or record != json.loads((folder / (name + ".json")).read_bytes())
        or sha(folder / (name + ".fbx")) != record["sha256"]
    ):
        raise ValueError("Changed mesh " + name)


def family(rooms, original):
    index = {m["name"]: m for m in rooms["meshes"]}
    names = {f"{PARENT}_{state}{suffix}" for state in STATES for suffix in ("", "_Far")}
    if (
        names != index.keys()
        or len(rooms["meshes"]) != len(names)
        or rooms["presentation_only"] is not True
        or rooms["contact_m"] != list(CONTACT)
    ):
        raise ValueError("House states")
    for name, m in index.items():
        near = index[name.removesuffix("_Far")]
        if (
            m["parent"] != original["parent"]
            or m["weather"]["sha256"] != original["wash"]
            or m["weather"]["uv"] != 2
            or m["wear_uv"] != 3
            or len(m["slots"]) != 10
            or m["slots"] != near["slots"]
            or name.removesuffix("_Far") != PARENT + "_" + m["state"]
            or (
                name.endswith("_Far")
                and (
                    m["near"] != near["sha256"]
                    or m["triangles"] > 0.3 * near["triangles"]
                )
            )
        ):
            raise ValueError("Wrong reduction, wear or source " + name)


def timing(motion):
    times = motion["landing_s"]
    if (
        motion["fps"] != FPS
        or motion["size"] != [1024, 64]
        or motion["format"] != "RGBA16F"
        or motion["samples"] != 64
        or motion["rows_per_sample"] != 1
        or not 0 <= motion["max_error_m"] < 0.01
        or len(times) != motion["mesh"]["chips"]
        or len(times) != len(PIECES)
        or not all(0 < t < 63 / FPS for t in times)
    ):
        raise ValueError("Window playback")


def verify(root):
    street(root.parent / "StreetDamage")
    folder = root / "Rooms"
    rooms = pinned(folder, "house_kit.json")
    family(rooms, json.loads((HERE / "street_release.json").read_bytes()))
    if sha(folder / rooms["mask"]) != rooms["sha256"]:
        raise ValueError("Changed wear")
    for m in rooms["meshes"]:
        payload(folder, m)
    folder = root / "Fall"
    motion = pinned(folder, "house_motion.json")
    timing(motion)
    if sha(folder / motion["table"]) != motion["sha256"]:
        raise ValueError("Changed window playback")
    payload(folder, motion["mesh"])


def release(root):
    verify(root)
    folder = root / "Sheets"
    sheets = pinned(folder, "house_sheets.json")
    if [s["name"] for s in sheets] != ["room_window", "room_overhead", "roof_plume"]:
        raise ValueError("Missing projections")
    for sheet in sheets:
        name = sheet["name"]
        data = (
            ["roof_plume_rlt.png", "roof_plume_bbf.png"] if name == "roof_plume" else []
        )
        if (
            json.loads((folder / (name + ".json")).read_bytes()) != sheet
            or sheet["data_linear"] != data
            or sheet["texture"] != name + ".png"
            or sheet["sha256"].keys() != set([sheet["texture"], *data])
            or not 0 < sheet["wrap_to_median_alpha_delta"] <= 2.5
        ):
            raise ValueError("Changed projection " + name)
        for fn, pin in sheet["sha256"].items():
            if sha(folder / fn) != pin:
                raise ValueError("Changed atlas " + fn)


if __name__ == "__main__":
    release(Path(sys.argv[1]).resolve())
