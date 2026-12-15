"""Pure rules of the shared importer (#758): reading and checking a hand-off record. No Unreal imports, so CI can test them.

A record is the JSON the art side writes beside each FBX (docs/art/claude-brief.md "Handoff for each asset"):
    name    asset name: letters, digits and underscores only (it becomes part of an asset path)
    units   "metres"         front  "-Y"
    size    [x, y, z] metres (Blender axes)
    slots   material slot names in source order
    bounds_min_m / bounds_max_m, or bounds [[min], [max]]   optional, Blender axes: with them the pivot is checked as well as the size
    footprint_m   optional [x, y] metres: the wall-line footprint centred on the pivot (#760). The importer turns it into two sockets,
                  Footprint_Min and Footprint_Max, which the game tests against the map polygon instead of the mesh bounds.
    attach_m      optional (#907): where a wreck's effects start, Blender axes in metres: {"fire": [x, y, z], "smoke": [x, y, z],
                  "hatches": [[x, y, z], ...]} (any of the three). The importer turns them into sockets Fire, Smoke and Hatch_0..N,
                  which the game's wreck fire reads. Each point lies within the record's bounds (ATTACH_SLACK_M outside at most).
Blender (x, y, z) metres become Unreal (x, -y, z) * 100 with the export settings in the brief.
"""
import json
import math
import re

SIZE_TOLERANCE_CM = 1.0
ATTACH_KEYS = ("fire", "smoke", "hatches")
MAX_HATCHES = 8
ATTACH_SLACK_M = 0.5      # an attach point may sit this far outside the bounds (a flame starts just above a hatch)
ATTACH_SOCKET_NAMES = ("Fire", "Smoke") + tuple(f"Hatch_{i}" for i in range(MAX_HATCHES))   # every socket attach_m can make
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")


class HandoffError(RuntimeError):
    pass


def check_record(rec, source="record"):
    """Returns the record, or raises HandoffError naming what is wrong with it."""
    if not isinstance(rec, dict):
        raise HandoffError(f"{source}: a record is a JSON object")
    for key in ("name", "size", "slots"):
        if key not in rec:
            raise HandoffError(f"{source}: record lacks '{key}'")
    name = rec["name"]
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise HandoffError(f"{source}: name {name!r} must be letters, digits and underscores, starting with a letter")
    if rec.get("units", "metres") != "metres" or rec.get("front", "-Y") != "-Y":
        raise HandoffError(f"{name}: only metres and front -Y are supported (got {rec.get('units')}, {rec.get('front')})")
    if "bounds" in rec:           # the art side's form: [[min x, y, z], [max x, y, z]]; same meaning as bounds_min_m / bounds_max_m
        pair = rec["bounds"]
        if not (isinstance(pair, list) and len(pair) == 2) or "bounds_min_m" in rec or "bounds_max_m" in rec:
            raise HandoffError(f"{name}: 'bounds' must be [min, max] and replaces bounds_min_m / bounds_max_m")
        rec = dict({k: v for k, v in rec.items() if k != "bounds"}, bounds_min_m=pair[0], bounds_max_m=pair[1])   # one form from here on
    for key in ("size", "bounds_min_m", "bounds_max_m"):
        if key in rec and not (isinstance(rec[key], list) and len(rec[key]) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in rec[key])):
            raise HandoffError(f"{name}: '{key}' must be three finite numbers")
    if "footprint_m" in rec:
        fp = rec["footprint_m"]
        if not (isinstance(fp, list) and len(fp) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 for v in fp)):
            raise HandoffError(f"{name}: 'footprint_m' must be two positive finite numbers [x, y]")
    if any(v <= 0 for v in rec["size"]):
        raise HandoffError(f"{name}: size must be positive")
    if ("bounds_min_m" in rec) != ("bounds_max_m" in rec):
        raise HandoffError(f"{name}: give both bounds_min_m and bounds_max_m or neither")
    if "attach_m" in rec:
        _check_attach(name, rec)
    slots = rec["slots"]
    if not (isinstance(slots, list) and slots and all(isinstance(s, str) and s for s in slots) and len(set(slots)) == len(slots)):
        raise HandoffError(f"{name}: slots must be a list of distinct, non-empty names")
    return rec


def _is_point(v):
    return isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v)


def _check_attach(name, rec):
    """attach_m is a dict of the known keys, each a point (hatches: up to MAX_HATCHES points), each within the bounds (or, with only
    a size, within the size box about the pivot) plus ATTACH_SLACK_M."""
    a = rec["attach_m"]
    if not isinstance(a, dict) or not a or set(a) - set(ATTACH_KEYS):
        raise HandoffError(f"{name}: 'attach_m' must be an object with some of {list(ATTACH_KEYS)}")
    points = [a[k] for k in ("fire", "smoke") if k in a]
    if "hatches" in a:
        h = a["hatches"]
        if not (isinstance(h, list) and 0 < len(h) <= MAX_HATCHES):
            raise HandoffError(f"{name}: 'attach_m.hatches' must list 1 to {MAX_HATCHES} points")
        points += h
    if not all(_is_point(p) for p in points):
        raise HandoffError(f"{name}: every 'attach_m' point must be three finite numbers")
    if "bounds_min_m" in rec:     # check_record has already turned a 'bounds' pair into these
        lo, hi = rec["bounds_min_m"], rec["bounds_max_m"]
    else:
        lo = [-rec["size"][0] / 2, -rec["size"][1] / 2, 0.0]
        hi = [rec["size"][0] / 2, rec["size"][1] / 2, rec["size"][2]]
    for p in points:
        if any(c < l - ATTACH_SLACK_M or c > u + ATTACH_SLACK_M for c, l, u in zip(p, lo, hi)):
            raise HandoffError(f"{name}: attach_m point {p} lies outside the model")


def attach_sockets_cm(rec):
    """[(socket name, (x, y, z) Unreal cm)] for the record's attach_m: Fire, Smoke, then Hatch_0.. in the record's order; [] when
    it has none. Blender y becomes -y."""
    a = rec.get("attach_m") or {}
    named = [("Fire", a["fire"])] if "fire" in a else []
    named += [("Smoke", a["smoke"])] if "smoke" in a else []
    named += [(f"Hatch_{i}", p) for i, p in enumerate(a.get("hatches", []))]
    return [(n, (p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)) for n, p in named]


def read_record(path):
    with open(path, encoding="utf-8") as f:
        try:
            rec = json.load(f)
        except ValueError as e:
            raise HandoffError(f"{path}: not JSON ({e})") from e
    return check_record(rec, path)


def expected_bounds_cm(rec):
    """((min x, y, z), (max x, y, z)) in Unreal centimetres from the record's Blender-axis bounds, or None when it gives only a size."""
    if "bounds_min_m" not in rec:
        return None
    lo, hi = rec["bounds_min_m"], rec["bounds_max_m"]
    return (lo[0] * 100.0, -hi[1] * 100.0, lo[2] * 100.0), (hi[0] * 100.0, -lo[1] * 100.0, hi[2] * 100.0)


def footprint_sockets_cm(rec):
    """((min x, y, z), (max x, y, z)) in Unreal centimetres of the record's footprint_m, centred on the pivot at ground level; None when
    the record has none. Blender y becomes -y, and the box is symmetric, so only the order of the two corners could differ."""
    if "footprint_m" not in rec:
        return None
    fx, fy = rec["footprint_m"]
    return (-fx * 50.0, -fy * 50.0, 0.0), (fx * 50.0, fy * 50.0, 0.0)


def problems(rec, got_min_cm, got_max_cm, got_slots):
    """What differs between an imported mesh (bounds in Unreal cm, slot names in order) and its record; [] when it matches."""
    name, out = rec["name"], []
    got = tuple(b - a for a, b in zip(got_min_cm, got_max_cm))
    want = tuple(v * 100.0 for v in rec["size"])
    if any(abs(g - w) > SIZE_TOLERANCE_CM for g, w in zip(got, want)):
        out.append(f"{name}: imported size {tuple(round(g, 1) for g in got)} cm, record says {want} cm (wrong units or scale?)")
    if list(got_slots) != list(rec["slots"]):
        out.append(f"{name}: imported slots {list(got_slots)}, record says {rec['slots']}")
    eb = expected_bounds_cm(rec)
    if eb and any(abs(a - c) > SIZE_TOLERANCE_CM for a, c in zip(tuple(got_min_cm) + tuple(got_max_cm), eb[0] + eb[1])):
        out.append(f"{name}: imported bounds {tuple(round(v, 1) for v in tuple(got_min_cm) + tuple(got_max_cm))} cm, record says {eb[0] + eb[1]} cm (pivot moved?)")
    return out
