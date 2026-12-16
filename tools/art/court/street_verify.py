"""Check the full street handoff before publishing its review."""

from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = "SM_Vale_west_6"
STEMS = {
    "west_6_OpenBay",
    "west_6_OpenRoof",
    "west_6_Rubble",
    "FracturedRoad",
    "TornVerge",
}
NEAR = {"SM_Vale_" + stem for stem in STEMS}


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(root):
    folder = root / "Kit"
    first = folder / "street.json"
    second = folder / "finish.json"
    near = json.loads(first.read_bytes())
    reduced = json.loads(second.read_bytes())
    if sha(first) != reduced["street"]:
        raise ValueError("Stale reduction")
    records = near["meshes"] + reduced["meshes"]
    index = {m["name"]: m for m in records}
    if len(records) != 2 * len(NEAR) or index.keys() != NEAR | {
        item + "_Far" for item in NEAR
    }:
        raise ValueError("Wrong mesh family")
    intact = root.parent / "Intact"
    wash = sha(intact / "T_Vale_west_6.png")
    if sha(intact / (PARENT + ".fbx")) != near["parent"]:
        raise ValueError("Stale parent")
    for name, spec in index.items():
        if (
            json.loads((folder / (name + ".json")).read_bytes()) != spec
            or sha(folder / (name + ".fbx")) != spec["sha256"]
        ):
            raise ValueError("Changed payload " + name)
        if (
            spec["slots"][-1] != "ValeFracture"
            or spec["triangles"] < 1
            or spec["units"] != "metres"
        ):
            raise ValueError("Unexpected material or size " + name)
        if name.endswith("_Far"):
            source = index[name[:-4]]
            if (
                spec["near"] != source["sha256"]
                or spec["triangles"] > 0.36 * source["triangles"]
                or spec["slots"] != source["slots"]
            ):
                raise ValueError("Stale far mesh " + name)
        if "_Open" in name:
            if (
                spec["parent"] != near["parent"]
                or spec["weather"]["sha256"] != wash
                or spec["weather"]["uv"] != 2
            ):
                raise ValueError("Wrong building atlas " + name)
    return dict(
        parent=near["parent"],
        wash=wash,
        manifests={f.name: sha(f) for f in (first, second)},
        assets={
            key: dict(triangles=m["triangles"], sha256=m["sha256"])
            for key, m in sorted(index.items())
        },
    )


def check_motion(folder):
    record = json.loads((HERE / "street_motion.json").read_bytes())
    if json.loads((folder / "motion.json").read_bytes()) != record:
        raise ValueError("Wrong motion release")
    if sha(folder / record["table"]) != record["sha256"]:
        raise ValueError("Wrong fragment motion")
    for mesh in record["meshes"]:
        name = mesh["name"]
        if (
            sha(folder / (name + ".fbx")) != mesh["sha256"]
            or json.loads((folder / (name + ".json")).read_bytes()) != mesh
        ):
            raise ValueError("Wrong fragment mesh " + name)


def verify(root):
    check_motion(root / "Motion")
    if inspect(root) != json.loads((HERE / "street_release.json").read_bytes()):
        raise ValueError("Street damage release has changed")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
