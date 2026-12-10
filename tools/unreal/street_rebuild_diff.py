"""Compare two dumps of the look-dev street (street_rebuild_dump.py): the rebuild check of #600, #599.

A full rebuild (setup_street_map.py, the imports, then CONTENTION_STREET_DEBRIS=1) must reproduce the level. Counting actors and
instances is not enough: the round-seven brick house shares its asset id with the first street's, so a rebuild that imported
the old one put the same number of actors, at the same path, with the old mesh in them (#599). So each record names what the
actor draws: its mesh asset path, the mesh's measured size and triangle count, its materials and its instance count, and two
dumps are equal only when the same multiset of records is in both.

A record is a dict: {"label", "class", "tags", "location_m", "components": [{"mesh", "size_cm", "triangles", "materials",
"instances"}]}. This module is plain Python (no Unreal): the dump is read from JSON.

  python tools/unreal/street_rebuild_diff.py before.json after.json     exit 0 when equal, 1 and the differences when not
"""
import collections
import json
import sys


def _component_key(c):
    return (c["mesh"], tuple(c["size_cm"]), c["triangles"], tuple(c["materials"]), c["instances"])


def record_key(record):
    """What identifies a record: its class, tags, place (to 10 cm) and what every component draws."""
    return (record["class"], tuple(sorted(record["tags"])), tuple(round(v, 1) for v in record["location_m"]),
            tuple(sorted(_component_key(c) for c in record["components"])))


def describe(key):
    cls, tags, place, components = key
    drawn = "; ".join(f"{m} {tuple(size)} cm, {tris} tris, materials {list(mats)}, {n} instances"
                      for m, size, tris, mats, n in components) or "no mesh"
    return f"{cls} [{','.join(tags)}] at ({place[0]}, {place[1]}, {place[2]}) m: {drawn}"


def diff(before, after):
    """[str] the differences between two dumps (lists of records): what only the first has and what only the second has.
    Empty when the two draw the same level."""
    a = collections.Counter(record_key(r) for r in before)
    b = collections.Counter(record_key(r) for r in after)
    out = []
    for key in sorted((a - b).elements()):
        out.append(f"only before: {describe(key)}")
    for key in sorted((b - a).elements()):
        out.append(f"only after:  {describe(key)}")
    return out


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        before = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        after = json.load(f)
    problems = diff(before, after)
    for line in problems:
        print(line)
    print(f"{len(before)} records before, {len(after)} after, {len(problems)} differences")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
