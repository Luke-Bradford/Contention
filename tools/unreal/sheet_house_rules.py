"""Pure rules of place_sheet_house.py (#746), kept out of the editor script so they are tested: which houses to place, and how a model is turned."""
import json
import os
import re

SHEETS = ("long", "end", "roof", "chimney")


def parse_houses(value):
    """The comma-separated CONTENTION_HOUSES list: each id is a plain name (it becomes a folder and an asset path), no duplicates, at least one."""
    ids = [h for h in value.split(",") if h]
    if not ids:
        raise ValueError("CONTENTION_HOUSES names no house")
    for h in ids:
        if not re.fullmatch(r"[A-Za-z0-9_]+", h):
            raise ValueError(f"house id {h!r}: letters, digits and underscore only")
    if len(set(ids)) != len(ids):
        raise ValueError(f"CONTENTION_HOUSES repeats a house: {ids}")
    return ids


def model_turn(facing_deg, front):
    """Sim degrees (anticlockwise from east) to turn a model by so that its front looks along the register's facing_deg.
    The model's long wall is at -y (normal -90 deg), its west end wall at -x (normal 180 deg)."""
    if front == "long":
        return facing_deg + 90.0
    if front == "end":
        return facing_deg + 180.0
    raise ValueError(f"front must be 'long' or 'end', not {front!r}")


def load_spec(specs_dir, house):
    with open(os.path.join(specs_dir, house + ".json"), encoding="utf-8") as f:
        spec = json.load(f)
    for key in ("L", "W", "eave", "ridge", "front", "trim", "gain", "sheet_m"):
        if key not in spec:
            raise ValueError(f"{house}: spec has no {key!r}")
    for key in ("gain", "sheet_m"):
        if sorted(spec[key]) != sorted(SHEETS):
            raise ValueError(f"{house}: spec {key} must name exactly {sorted(SHEETS)}, has {sorted(spec[key])}")
    return spec
