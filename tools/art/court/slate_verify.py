"""Validate the local west_6 art package and its dependencies before review."""

from pathlib import Path
import json
import math
import sys
from house_clock import HERE, FPS
from slate_plan import STATES
from street_verify import verify, sha, PARENT


def record(root, file):
    expected = json.loads((HERE / file).read_bytes())
    if json.loads((root / file).read_bytes()) != expected:
        raise ValueError("Unselected record " + file)
    return expected


def mesh(folder, spec):
    name = spec["name"]
    if (
        not name.isidentifier()
        or spec["plot"] != "west_6"
        or spec["units"] != "metres"
        or spec["slots"][-1] != "ValeFracture"
        or spec["triangles"] < 1
        or json.loads((folder / (name + ".json")).read_bytes()) != spec
        or sha(folder / (name + ".fbx")) != spec["sha256"]
    ):
        raise ValueError("Wrong west_6 payload " + name)


def states(specs, parent):
    if len(specs) != 2 * len(STATES):
        raise ValueError("Missing roof state")
    for i, spec in enumerate(specs):
        first = specs[i - i % 2]
        state = STATES[i // 2]
        if (
            spec["name"] != PARENT + "_" + state + ("_Far" if i % 2 else "")
            or spec["state"] != state
            or spec["wear_uv"] != 3
            or spec["weather"]["uv"] != 2
            or spec["weather"]["sha256"] != parent["wash"]
            or spec["parent"] != parent["parent"]
            or spec["slots"] != specs[0]["slots"]
            or len(spec["slots"]) != 10
            or spec["mask"] != "T_west_6_" + ("Exposed" if i >= 6 else "Split") + ".png"
            or spec["mask_sha256"] != first["mask_sha256"]
        ):
            raise ValueError("Wrong house registration")
        if i % 2 and (
            spec["near"] != first["sha256"]
            or spec["triangles"] > 0.3 * first["triangles"]
        ):
            raise ValueError("Wrong distance mesh")


def timetable(info):
    if info["fps"] != FPS or info["samples"] != 40 or len(info["batches"]) != 2:
        raise ValueError("Wrong collapse duration")
    for i, b in enumerate(info["batches"]):
        rec = b["mesh"]
        width, height = b["size"]
        rows = b["rows_per_sample"]
        if (
            rec["name"] != PARENT + "_" + ("Corner" if i else "Stack") + "Drop"
            or b["table"] != "T_west_6_" + ("Corner" if i else "Stack") + "Drop.exr"
            or (rec["panels"], b["vertices"]) != ((33, 2776), (12, 656))[i]
            or len(b["land_s"]) != rec["panels"]
            or not 0 <= b["max_error_m"] < 0.01
            or width != 1024
            or rows != (b["vertices"] + width - 1) // width
            or rows * info["samples"] > height
            or rec["motion_bounds"][0][2] < 2.925
            or any(
                not math.isfinite(t) or not 0 < t < (info["samples"] - 1) / FPS
                for t in b["land_s"]
            )
        ):
            raise ValueError("Wrong collapse table")


def verify_rest(specs, motion):
    if len(specs) != 2:
        raise ValueError("Missing resting state")
    for i, (spec, state) in enumerate(zip(specs, ["Split", "Exposed"], strict=True)):
        parents = [b["mesh"] for b in motion["batches"][: i + 1]]
        if (
            spec["name"] != PARENT + "_" + state + "Rest_Far"
            or spec["slots"] != ["ValeFracture"]
            or spec["at_rest"] != [p["sha256"] for p in parents]
            or spec["bounds"][0][2] < 2.925
            or not 0 < spec["triangles"] <= 0.2 * sum(p["triangles"] for p in parents)
        ):
            raise ValueError("Wrong resting state")


def check(root):
    folder = root / "Kit"
    kit = record(folder, "slate_kit.json")
    if kit["presentation_only"] is not True:
        raise ValueError("Art only")
    verify(root.parent / "StreetDamage")
    states(kit["meshes"], json.loads((HERE / "street_release.json").read_bytes()))
    for spec in kit["meshes"]:
        mesh(folder, spec)
        if sha(folder / spec["mask"]) != spec["mask_sha256"]:
            raise ValueError("Changed deposit map")
    folder = root / "Fall"
    motion = record(folder, "slate_motion.json")
    timetable(motion)
    for b in motion["batches"]:
        mesh(folder, b["mesh"])
        if sha(folder / b["table"]) != b["sha256"]:
            raise ValueError("Changed motion table")
    folder = root / "Rest"
    rest = record(folder, "slate_rest.json")["meshes"]
    verify_rest(rest, motion)
    for spec in rest:
        mesh(folder, spec)


if __name__ == "__main__":
    (arg,) = sys.argv[1:]
    check(Path(arg).resolve(strict=True))
