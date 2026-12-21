#!/usr/bin/env python3
"""Validate Contention balance data (ADR-0007).

Checks every CSV row against its JSON schema, then cross-references
(units -> factions, units -> weapons) and a banned-words list (ADR-0008).
Exit code 1 on any problem. Run: python3 tools/data/validate.py
Needs jsonschema; a real (nominal false) map's georeference also needs pyproj==3.8.0 (#303).
"""
from __future__ import annotations

import csv
import functools
import json
import math
import re
import sys
from pathlib import Path

import map_checks  # same folder: tools/data/ is on sys.path when this runs as a script

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    sys.exit("pip install jsonschema")

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

# Real product names / marks we must not use (ADR-0008). Extend as needed.
BANNED = re.compile(
    r"\b(abrams|black ?hawk|apache|leopard|challenger|bradley|stryker|javelin|"
    r"armata|kornet|sikorsky|lockheed|raytheon|rheinmetall|boeing|bae)\b",
    re.IGNORECASE,
)


def coerce(value: str, spec: dict):
    """Turn a CSV string into the type the schema expects."""
    t = spec.get("type")
    if t == "array":
        return [v for v in value.split(";") if v]
    if t == "integer":
        return int(value)
    if t == "number":
        return float(value)
    return value


class DuplicateKeyError(ValueError):
    """A JSON object repeats a key. `paths` names each repeat as `a/0/b` (array indices as numbers;
    a key's own `~` and `/` escaped as `~0` and `~1`, as in a JSON Pointer)."""

    def __init__(self, paths: list[str]):
        super().__init__("duplicate key " + ", ".join(f"'{p}'" for p in paths))
        self.paths = paths


def read_json(path: Path):
    """Parse a JSON file like json.loads, but raise DuplicateKeyError if any object repeats a key (#434).

    json.loads silently keeps the last of two equal keys, so a copy-paste slip would override a value
    with no error. The hook only sees one object's pairs, not where that object sits, so it records the
    object itself and a walk over the finished document turns each into a key path. The recorded objects
    are held (not just their id()), so a discarded one cannot free its id for a later object to reuse.
    """
    repeated: dict[int, tuple[dict, list[str]]] = {}

    def keep_repeats(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                repeated.setdefault(id(obj), (obj, []))[1].append(k)
            obj[k] = v
        return obj

    doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=keep_repeats)
    if not repeated:
        return doc
    paths: list[str] = []

    def step(key: str) -> str:
        """A key as a JSON Pointer step (RFC 6901): `~` -> `~0`, `/` -> `~1`, so a key holding `/` stays one step."""
        return key.replace("~", "~0").replace("/", "~1")

    def walk(node, where: list[str]) -> None:
        if isinstance(node, dict):
            if (hit := repeated.get(id(node))) is not None and hit[0] is node:
                paths.extend("/".join([*where, step(k)]) for k in hit[1])
            for k, v in node.items():
                walk(v, [*where, step(k)])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, [*where, str(i)])

    # A repeat inside a value that a later repeat overwrote is not reachable any more; the outer repeat that
    # dropped it is, so at least one path is always named, and the inner one shows up once that is fixed.
    walk(doc, [])
    raise DuplicateKeyError(paths)


def load_json(path: Path, errors: list[str]) -> dict | None:
    """A data JSON file, or None with the reason appended to errors (missing, unreadable, bad syntax,
    repeated key)."""
    label = path.relative_to(DATA).as_posix() if path.is_relative_to(DATA) else path.name
    try:
        doc = read_json(path)
    except DuplicateKeyError as e:
        errors.extend(f"{label}: duplicate key '{p}' (JSON keeps only the last one)" for p in e.paths)
        return None
    except OSError as e:
        errors.append(f"{label}: cannot read ({e.strerror})")
        return None
    except json.JSONDecodeError as e:
        errors.append(f"{label}: invalid JSON at line {e.lineno} column {e.colno}: {e.msg}")
        return None
    except UnicodeDecodeError:
        errors.append(f"{label}: not UTF-8 text")
        return None
    if not isinstance(doc, dict):
        errors.append(f"{label}: top level must be an object")
        return None
    return doc


@functools.cache
def load_schema(name: str) -> dict:
    """Each schema is parsed once, however many checks read it."""
    return read_json(DATA / "schema" / name)


def schema_errors(label: str, doc, schema_name: str) -> list[str]:
    """`label: path: message` per schema error in `doc`, or `label: message` when the error is at the root."""
    return [f"{label}: {'/'.join(map(str, e.path))}: {e.message}" if e.path else f"{label}: {e.message}"
            for e in Draft202012Validator(load_schema(schema_name)).iter_errors(doc)]


def load_rows(csv_name: str, schema_name: str, errors: list[str], key: str = "id") -> list[dict]:
    schema = load_schema(schema_name)
    validator = Draft202012Validator(schema)
    props = schema["properties"]
    rows = []
    with open(DATA / csv_name, newline="", encoding="utf-8") as f:
        for line_no, raw in enumerate(csv.DictReader(f), start=2):
            try:
                row = {k: coerce(v, props.get(k, {})) for k, v in raw.items()}
            except ValueError as e:
                errors.append(f"{csv_name}:{line_no}: {e}")
                continue
            for err in validator.iter_errors(row):
                path = ".".join(str(p) for p in err.path) or "(row)"
                errors.append(f"{csv_name}:{line_no}: {path}: {err.message}")
            for k, v in raw.items():
                if k != "reference_class" and BANNED.search(v or ""):
                    errors.append(f"{csv_name}:{line_no}: {k}: real trademark/product name '{v}' (ADR-0008)")
            rows.append(row)
    ids = [r.get(key) for r in rows]
    for dup in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"{csv_name}: duplicate {key} '{dup}'")
    return rows


def missing_keys(rows: list[dict], key: str, allowed: list[str]) -> list[str]:
    """Enum values with no row, for tables that must list every value (terrain classes, mobility classes)."""
    present = {r.get(key) for r in rows}
    return [v for v in allowed if v not in present]


def load_complete_table(csv_name: str, schema_name: str, key: str,
                        errors: list[str]) -> tuple[list[dict], bool]:
    """(rows, ok) for a table that must have exactly one row per value of its `key` enum: schema-checked,
    duplicates rejected (load_rows), and one error per enum value with no row. `ok` is True when this table
    produced no error, judged on its own errors rather than on the length of the shared list (#258)."""
    own: list[str] = []
    rows = load_rows(csv_name, schema_name, own, key=key)
    allowed = load_schema(schema_name)["properties"][key]["enum"]
    own.extend(f"{csv_name}: no row for {key} '{v}'" for v in missing_keys(rows, key, allowed))
    errors.extend(own)
    return rows, not own


def role_gaps(units: list[dict], faction_ids: list[str], core_roles: list[str]) -> list[str]:
    """One error per playable faction per core role it does not field (docs/design/factions.md:
    shared roles everywhere so balance stays readable)."""
    fielded = {(u.get("faction"), u.get("role")) for u in units}
    return [f"units.csv: faction '{f}' has no unit in core role '{r}'"
            for f in faction_ids for r in core_roles if (f, r) not in fielded]


def combat_rules_errors(doc: dict, terrain_classes: list[str], unit_classes: list[str]) -> list[str]:
    """Cross-checks on a schema-valid combat_rules.json (#72, #82) that JSON Schema can't express."""
    errors: list[str] = []
    for section, expected in (("terrain", terrain_classes), ("unit_classes", unit_classes)):
        keys = set(doc[section])
        for missing in sorted(set(expected) - keys):
            errors.append(f"combat_rules.json: {section} has no entry for '{missing}'")
        for extra in sorted(keys - set(expected)):
            errors.append(f"combat_rules.json: {section}: '{extra}' is not a known class")
    s = doc["suppression"]
    sup, pin, broken, cap = s["states"]["suppressed"], s["states"]["pinned"], s["broken"], s["cap"]
    for name, st in (("suppressed", sup), ("pinned", pin)):
        if not st["exit"] < st["enter"]:
            errors.append(f"combat_rules.json: suppression.states.{name}: exit must be below enter")
    if not pin["enter"] > sup["enter"]:
        errors.append("combat_rules.json: suppression.states.pinned.enter must be above suppressed.enter")
    if not pin["exit"] > sup["exit"]:
        errors.append("combat_rules.json: suppression.states.pinned.exit must be above suppressed.exit")
    if not pin["enter"] <= cap:
        errors.append("combat_rules.json: suppression.states.pinned.enter must not exceed suppression.cap")
    if not broken["exit_mean"] < broken["enter_mean"] <= cap:
        errors.append("combat_rules.json: suppression.broken needs exit_mean < enter_mean <= suppression.cap")
    for name, uc in doc["unit_classes"].items():
        if not uc["air"] and not (uc["spot_range_m"] > 0 and uc["signature"] > 0):
            errors.append(f"combat_rules.json: unit_classes.{name}: ground classes need spot_range_m > 0 "
                          "and signature > 0")
    return errors


DIRECT_FIRE_KINDS = ("small_arms", "mg", "cannon", "atgm")


def vehicle_damage_errors(doc: dict, weapon_kind: dict[str, str], faction_ids: set[str] | None,
                          units: dict[str, dict] | None = None) -> list[str]:
    """Cross-checks on combat_rules.json `vehicle_damage` (#136, vehicles.md §8; #148). `faction_ids` is
    None when factions.json failed its schema: check 4a is skipped rather than reporting every faction.
    `units` maps each units.csv id to its row (load_rows keeps schema-invalid rows, so fields are read with
    .get); check 4b (#152, after the crew rows of #150) runs only when it and `faction_ids` are given."""
    errors: list[str] = []
    where = "combat_rules.json: vehicle_damage"
    vd = doc["vehicle_damage"]
    for facing, row in vd["outcomes"].items():                                           # 1
        if sum(row.values()) != 100:
            errors.append(f"{where}.outcomes.{facing}: weights sum to {sum(row.values())}, not 100")
    for w in vd["top_attack_weapons"]:                                                   # 2
        if w not in weapon_kind:
            errors.append(f"{where}.top_attack_weapons: unknown weapon '{w}'")
        elif weapon_kind[w] not in DIRECT_FIRE_KINDS:
            errors.append(f"{where}.top_attack_weapons: '{w}' is kind '{weapon_kind[w]}', not direct fire")
    crewed = {c for c, uc in doc["unit_classes"].items() if not uc["air"] and not uc["uses_cover"]}  # 3
    for missing in sorted(crewed - set(vd["crew"])):
        errors.append(f"{where}.crew has no entry for vehicle class '{missing}'")
    for extra in sorted(set(vd["crew"]) - crewed):
        errors.append(f"{where}.crew: '{extra}' is not a ground vehicle class")
    if faction_ids is not None:                                                          # 4a
        for missing in sorted(faction_ids - set(vd["crew_units"])):
            errors.append(f"{where}.crew_units has no entry for faction '{missing}'")
        for extra in sorted(set(vd["crew_units"]) - faction_ids):
            errors.append(f"{where}.crew_units: '{extra}' is not a faction")
    # 4b needs known factions too: it judges only entries 4a accepts and crew rows whose faction has an entry,
    # so one wrong key is reported once (by 4a), not again as a bad or unnamed crew row.
    if units is not None and faction_ids is not None:                                    # 4b
        largest_crew = max(vd["crew"].values(), default=0)
        listed = {f: uid for f, uid in vd["crew_units"].items() if f in faction_ids}
        for faction, uid in listed.items():
            label = f"{where}.crew_units.{faction}: '{uid}'"
            if uid not in units:
                errors.append(f"{label} is not a units.csv id")
                continue
            u = units[uid]
            if u.get("faction") != faction:
                errors.append(f"{label} belongs to faction '{u.get('faction')}', not '{faction}'")
            if u.get("class") != "infantry":
                errors.append(f"{label} has class '{u.get('class')}', not 'infantry'")
            if u.get("role") != "crew":
                errors.append(f"{label} has role '{u.get('role')}', not 'crew'")
            size = u.get("size")
            if not isinstance(size, int) or size < largest_crew:
                errors.append(f"{label} has size {size}, below the largest crew ({largest_crew})")
            first = (u.get("weapons") or [None])[0]
            if weapon_kind.get(first) not in DIRECT_FIRE_KINDS:
                errors.append(f"{label}: first weapon '{first}' is not a direct-fire weapon")
        named = set(listed.values())
        for uid in sorted(uid for uid, u in units.items()
                          if u.get("role") == "crew" and u.get("faction") in listed and uid not in named):
            errors.append(f"units.csv: '{uid}' has role 'crew' but is not named in {where}.crew_units")
    if not vd["front_half_arc_deg"] + vd["rear_half_arc_deg"] < 180:                     # 5
        errors.append(f"{where}: front_half_arc_deg + rear_half_arc_deg must be below 180 (no side arc left)")
    if not vd["bail_survive"]["brewed_up"] <= vd["bail_survive"]["knocked_out"]:          # 6
        errors.append(f"{where}.bail_survive: brewed_up must not exceed knocked_out")
    return errors


def he_errors(doc: dict, weapons: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `he` (#180, indirect-fire.md §2; #184). `weapons` maps each
    weapons.csv id to its row (schema-typed: range_m is a number)."""
    errors: list[str] = []
    where = "combat_rules.json: he"
    he = doc["he"]
    rows, not_yet = he["weapons"], he["not_yet"]
    breach_weapon = doc.get("breach", {}).get("weapon")  # engineers.md §18 check 1: a third home (#446)
    for w in [*rows, *not_yet]:                                                          # 1
        if w not in weapons:
            errors.append(f"{where}: unknown weapon '{w}'")
    for w in sorted(set(rows) & set(not_yet)):
        errors.append(f"{where}: '{w}' is in both weapons and not_yet")
    for w, row in weapons.items():                                                       # 2
        if row.get("kind") == "he" and w not in rows and w not in not_yet and w != breach_weapon:
            errors.append(f"{where}: kind-he weapon '{w}' is in neither weapons nor not_yet, "
                          "and is not breach.weapon")
    for w, r in rows.items():
        label = f"{where}.weapons.{w}"
        kind = weapons.get(w, {}).get("kind")
        need = "cannon" if r["delivery"] == "direct_soft" else "he"                      # 3
        if kind is not None and kind != need:
            errors.append(f"{label}: delivery '{r['delivery']}' needs kind '{need}', not '{kind}'")
        if not r["vehicle_hit_m"] <= r["inner_m"] < r["outer_m"] <= r["supp_radius_m"]:   # 4
            errors.append(f"{label}: needs vehicle_hit_m <= inner_m < outer_m <= supp_radius_m")
        if r["delivery"] == "indirect":                                                  # 5
            rng = weapons.get(w, {}).get("range_m")
            if rng is not None and not r["min_range_m"] < rng:
                errors.append(f"{label}: min_range_m {r['min_range_m']} must be below range_m {rng}")
            if not r["spread_final_m"] <= r["spread_first_m"]:
                errors.append(f"{label}: spread_final_m must not exceed spread_first_m")
        elif not r["spread_near_m"] <= r["spread_far_m"]:                                # 6
            errors.append(f"{label}: spread_near_m must not exceed spread_far_m")
    if set(he["cover_exposure"]) != set(doc["cover"]):                                   # 7
        errors.append(f"{where}.cover_exposure keys {sorted(he['cover_exposure'])} must equal cover keys "
                      f"{sorted(doc['cover'])}")
    return errors


def smoke_errors(doc: dict, unit_class: dict[str, str]) -> list[str]:
    """Cross-checks on combat_rules.json `smoke` (#181, combat.md §6; #194). `unit_class` maps each units.csv
    id to its class."""
    errors: list[str] = []
    where = "combat_rules.json: smoke"
    sm, classes = doc["smoke"], doc["unit_classes"]
    crewed = set(doc["vehicle_damage"]["crew"])

    def source_errors(label: str, cls: str | None, entry: dict) -> None:
        src = entry["source"]
        if cls is not None:                                                              # 2
            if src == "grenade" and not classes[cls]["uses_cover"]:
                errors.append(f"{label}: source 'grenade' needs a class that uses cover, not '{cls}'")
            if src == "discharger" and cls not in crewed:
                errors.append(f"{label}: source 'discharger' needs a crewed vehicle class, not '{cls}'")
        if (src == "none") != (entry["charges"] == 0):                                   # 4
            errors.append(f"{label}: source 'none' if and only if charges is 0")

    for cls, entry in sm["carriers"].items():                                            # 1
        label = f"{where}.carriers.{cls}"
        if cls not in classes:
            errors.append(f"{label}: not a unit class")
            source_errors(label, None, entry)
            continue
        if classes[cls]["air"]:
            errors.append(f"{label}: air classes cannot carry smoke")
        source_errors(label, cls, entry)
    for uid, entry in sm["unit_overrides"].items():                                      # 3
        label = f"{where}.unit_overrides.{uid}"
        if uid not in unit_class:
            errors.append(f"{label}: not a units.csv id")
            source_errors(label, None, entry)
        else:
            source_errors(label, unit_class[uid] if unit_class[uid] in classes else None, entry)
    indirect = {w for w, r in doc["he"]["weapons"].items() if r["delivery"] == "indirect"}
    for w in sm["shells"]:                                                               # 5
        if w not in indirect:
            errors.append(f"{where}.shells.{w}: not an indirect he weapon")
    clouds = [(f"{where}.sources.{k}", v) for k, v in sm["sources"].items()] + \
        [(f"{where}.shells.{k}", v) for k, v in sm["shells"].items()]
    for label, c in clouds:                                                              # 6
        if c["radius_m"] % 2 != 0:
            errors.append(f"{label}: radius_m {c['radius_m']} must be even (whole 2 m cells)")
        if not c["build_s"] + c["fade_s"] <= c["life_s"]:
            errors.append(f"{label}: build_s + fade_s must not exceed life_s")
    for i, off in enumerate(sm["sources"]["discharger"]["offsets_m"]):                   # 7
        if not off[0] > 0:
            errors.append(f"{where}.sources.discharger.offsets_m[{i}]: forward_m must be above 0")
    return errors


def ai_errors(doc: dict) -> list[str]:
    """Cross-check on combat_rules.json `ai` (#200, opponent-ai.md §12; #206): JSON Schema cannot say that
    `default_level` names a key of `levels`."""
    ai = doc["ai"]
    if ai["default_level"] not in ai["levels"]:
        return [f"combat_rules.json: ai.default_level '{ai['default_level']}' is not a level "
                f"(levels: {sorted(ai['levels'])})"]
    return []


def blast_dust_errors(doc: dict, terrain_classes: list[str]) -> list[str]:
    """Cross-checks on combat_rules.json `blast_dust` (#937, weather.md §5, §11 item 1, checks 3-5), on a
    schema-valid doc. Nothing to check without the block."""
    if "blast_dust" not in doc:
        return []
    bd, where = doc["blast_dust"], "combat_rules.json: blast_dust"
    he_weapons = doc["he"]["weapons"]
    errors: list[str] = []
    for w, c in bd["weapons"].items():
        label = f"{where}.weapons.{w}"
        if w not in he_weapons:                                                                         # 3
            errors.append(f"{label}: not a he.weapons key")
        elif he_weapons[w].get("delivery") != "indirect":
            errors.append(f"{label}: he.weapons delivery is '{he_weapons[w].get('delivery')}', needs 'indirect' "
                          "(direct HE raises no dust cloud, weather.md §5)")
        if c["radius_m"] % 2 != 0:                                                                      # 4
            errors.append(f"{label}: radius_m {c['radius_m']} must be even (whole 2 m cells)")
        if c["build_s"] + c["fade_s"] > c["life_s"]:
            errors.append(f"{label}: build_s {c['build_s']} + fade_s {c['fade_s']} is over life_s {c['life_s']}")
    for t in bd["no_dust_terrain"]:                                                                     # 5
        if t not in terrain_classes:
            errors.append(f"{where}.no_dust_terrain: '{t}' is not a terrain.csv class")
    return errors


def scenario_weather_errors(s: dict, label: str, presets: set[str] | None) -> list[str]:
    """Checks 1-2 of #937 (weather.md §2.3, §3) on a schema-valid scenario. `presets` is the set of
    combat_rules.json weather.presets keys: empty when combat_rules.json has no `weather` block, None when it is
    unusable (then the names are unknown, not wrong, and only the order is checked)."""
    if "weather" not in s:
        return []
    wx, where = s["weather"], f"{label}: weather"
    errors: list[str] = []
    if presets is not None:                                                                             # 1
        if not presets:
            errors.append(f"{where}: combat_rules.json has no weather block to name presets from")
        else:
            names = [("start", wx["start"])] + [(f"changes[{i}].to", c["to"])
                                                for i, c in enumerate(wx.get("changes", []))]
            errors += [f"{where}.{at}: '{name}' is not a combat_rules.json weather.presets key"
                       for at, name in names if name not in presets]
    changes = wx.get("changes", [])
    for i, (a, b) in enumerate(zip(changes, changes[1:])):                                              # 2
        if a["at_s"] + a["over_s"] > b["at_s"]:
            errors.append(f"{where}.changes[{i + 1}]: starts at {b['at_s']} s, before changes[{i}] ends "
                          f"({a['at_s']} + {a['over_s']} s)")
        # The same rule on the ticks the sim rounds each time to (#1087; simcore map.cpp, PR #1086): rounding
        # at_s and over_s separately can break it by one tick where the seconds hold (0.025 + 0.025 vs 0.05).
        elif weather_ticks(a["at_s"]) + weather_ticks(a["over_s"]) > weather_ticks(b["at_s"]):
            errors.append(f"{where}.changes[{i + 1}]: starts at tick {weather_ticks(b['at_s'])}, before "
                          f"changes[{i}] ends at tick {weather_ticks(a['at_s']) + weather_ticks(a['over_s'])} "
                          f"(times round to {1 / TICKS_PER_SECOND} s ticks)")
    return errors


TICKS_PER_SECOND = 20  # simcore kTicksPerSecond (simcore/include/simcore/types.h)


def weather_ticks(seconds: float) -> int:
    """A weather time in ticks as simcore's scenario loader rounds it: std::llround(seconds * 20), which rounds
    halves away from zero. Python's round() rounds halves to even, so it is not used. v - floor(v) is exact."""
    v = seconds * TICKS_PER_SECOND
    f = math.floor(v)
    return f + 1 if v - f >= 0.5 else f


def garrison_errors(doc: dict) -> list[str]:
    """Cross-checks on combat_rules.json `garrison` (#201, buildings.md §18 check 4; #224)."""
    g, where = doc["garrison"], "combat_rules.json: garrison"
    errors: list[str] = []
    if g["door_radius_m"] < 1.0:
        errors.append(f"{where}.door_radius_m {g['door_radius_m']} must be at least 1.0 (half a cell plus slack)")
    if not g["reslot_hold_s"] < g["reslot_s"]:
        errors.append(f"{where}.reslot_hold_s {g['reslot_hold_s']} must be below reslot_s {g['reslot_s']}")
    return errors


def building_damage_errors(doc: dict) -> list[str]:
    """Cross-checks on combat_rules.json `building_damage` (#267, buildings.md §19.15; #296). The schema fixes
    the state ids and their order, state 0 as the identity, and min_pct 0 and 100 at the two ends."""
    bd, where = doc["building_damage"], "combat_rules.json: building_damage"
    # structure_per_hit is optional: #614 scores buildings from the destruction matrix and drops it.
    errors = [f"{where}.structure_per_hit: '{w}' is not a he.weapons key"                          # 1
              for w in bd.get("structure_per_hit", {}) if w not in doc["he"]["weapons"]]
    states = bd["states"]
    for prev, cur in zip(states, states[1:]):                                                       # 2
        if not cur["min_pct"] > prev["min_pct"]:
            errors.append(f"{where}.states.{cur['id']}: min_pct {cur['min_pct']} must be above "
                          f"{prev['id']} min_pct {prev['min_pct']}")
    pen = doc["garrison"]["cover"]["block_pen"]                                                     # 3 (#711)
    for st in states:
        if "cover" in st and st["cover"]["block_pen"] != pen:
            errors.append(f"{where}.states.{st['id']}.cover: block_pen {st['cover']['block_pen']} must equal "
                          f"garrison.cover.block_pen {pen} (construction.md §5.2: the wall sets block_pen)")
    return errors


def building_fire_errors(doc: dict) -> list[str]:
    """Cross-checks on combat_rules.json `building_fire` (#1034, building-fire.md §3, §17 item 1), on a
    schema-valid doc; the schema fixes the class keys and each value's range. Nothing to check without the
    block. Check 6 (no data/constructions.json, so nothing can burn) is already an error: load_json fails it."""
    if "building_fire" not in doc:
        return []
    bf, where = doc["building_fire"], "combat_rules.json: building_fire"
    g, smoke = doc["garrison"], bf["smoke"]
    n_states = len(doc["building_damage"]["states"])
    max_points = doc["destruction"]["max_points"] if "destruction" in doc else None  # optional block
    clear_s = g["max_capacity"] * g["door_interval_s"]  # a full garrison through one door (§7)
    errors: list[str] = []
    for name, c in bf["classes"].items():
        at = f"{where}.classes.{name}"
        if not 0 < c["untenable_s"] < c["fall_s"] < c["burn_s"]:                                       # 1
            errors.append(f"{at}: needs 0 < untenable_s {c['untenable_s']} < fall_s {c['fall_s']} "
                          f"< burn_s {c['burn_s']}")
        if c["fall_s"] - c["untenable_s"] < clear_s:                                                    # 2
            errors.append(f"{at}: fall_s - untenable_s is {c['fall_s'] - c['untenable_s']} s, under the "
                          f"{clear_s:g} s a full garrison takes to leave (garrison.max_capacity "
                          f"{g['max_capacity']} x door_interval_s {g['door_interval_s']})")
        if smoke["build_s"] + smoke["fade_s"] > c["burn_s"]:                                            # 3
            errors.append(f"{at}: burn_s {c['burn_s']} is under smoke.build_s {smoke['build_s']} "
                          f"+ smoke.fade_s {smoke['fade_s']}")
        if c["burnt_state"] >= n_states:                                                                # 4
            errors.append(f"{at}.burnt_state {c['burnt_state']} is not a building_damage state "
                          f"(there are {n_states})")
        if max_points is not None and c["ignite_points"] > max_points:                                  # 5
            errors.append(f"{at}.ignite_points {c['ignite_points']} is above destruction.max_points "
                          f"{max_points}: F is capped there, so it never catches")
    return errors


# construction.md §11 item 1 (#711), check 2: the layers a record's material key may name, per table.
CONSTRUCTION_LAYERS = (
    ("walls", "structure", ("structure",)),
    ("walls", "frame", ("frame",)),
    ("roofs", "covering", ("covering",)),
    ("roofs", "structure", ("frame", "structure")),
    ("floors", "structure", ("frame", "structure")),
    ("openings", "material", ("glazing", "structure", "covering")),  # windows: glazing; doors: boards or sheet
)


def constructions_errors(doc: dict) -> list[str]:
    """Cross-checks on a schema-valid data/constructions.json (#711, construction.md §11 item 1): check 2, every
    material a wall, roof, floor or opening names exists with the layer its key needs; checks 3 and 4 on
    `defaults`. Checks 3-6 on maps are map_checks.construction_map_errors and construction_dressing_errors."""
    errors: list[str] = []
    for table, key, layers in CONSTRUCTION_LAYERS:
        for name, record in doc[table].items():
            if key not in record:  # only walls[].frame is optional
                continue
            where = f"{map_checks.CONSTRUCTIONS_FILE}: {table}.{name}.{key}"
            material = doc["materials"].get(record[key])
            if material is None:
                errors.append(f"{where}: '{record[key]}' is not a materials key")
            elif material["layer"] not in layers:
                errors.append(f"{where}: '{record[key]}' is a material of layer '{material['layer']}', "
                              f"needs {' or '.join(repr(layer) for layer in layers)}")
    for kind, c in doc["defaults"].items():
        where = f"{map_checks.CONSTRUCTIONS_FILE}: defaults.{kind}"
        errors.extend(map_checks.construction_ref_errors(where, c, doc))
        errors.extend(map_checks.construction_sim_errors(where, c, doc))
    return errors


def missiles_errors(doc: dict, weapons: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `missiles` (#382, vehicles.md §10.5). The block is optional until
    the sim reads it (#383 adds it and its schema): absent, nothing is checked. `weapons` maps each
    weapons.csv id to its row (schema-typed: range_m is a number)."""
    if "missiles" not in doc:
        return []
    ms, where = doc["missiles"], "combat_rules.json: missiles"
    errors: list[str] = []
    for w, row in ms["weapons"].items():
        label = f"{where}.weapons.{w}"
        if w not in weapons:                                                             # 1
            errors.append(f"{label}: not a weapons.csv id")
            continue
        if weapons[w]["kind"] != "atgm":                                                 # 2
            errors.append(f"{label}: is kind '{weapons[w]['kind']}', not 'atgm'")
        rng = weapons[w]["range_m"]  # load_rows keeps a row only once range_m has coerced to a number
        if not row["min_range_m"] < rng:                                                 # 3
            errors.append(f"{label}: min_range_m {row['min_range_m']} must be below range_m {rng}")
    classes = doc["unit_classes"]  # schema $defs/classRow requires `air` (test: Missiles.test_schema_requires_air)
    for cls in ms["warning_classes"]:                                                    # 4
        if cls not in classes:
            errors.append(f"{where}.warning_classes: '{cls}' is not a unit class")
        elif classes[cls]["air"]:
            errors.append(f"{where}.warning_classes: '{cls}' is an air class")
    return errors


STANCE_ORDER = ("prone", "crouched", "standing")  # height-sight.md §2.1: eye heights strictly rise in this order


def hulks_errors(doc: dict) -> list[str]:
    """Cross-checks on combat_rules.json `hulks` (#1334, docs/design/wrecks.md §10, #1319). The block is optional
    (review lesson 61): absent, nothing is checked. The schema holds ranges, keys and types.

    1. footprint_m: each class's length_m >= width_m.
    2. footprint_m's classes equal vehicle_damage.crew's (the vehicle classes that can die and leave a hulk).
    3. burning.smoke: build_s + fade_s <= burning.burn_s (the cloud is gone by the time the fire is out).
    4. immobilised true: los.peek_cells >= 2 and features.hulk.peek, so a live immobilised vehicle is never hidden
       by its own hulk (wrecks.md §3.1: every footprint cell is within Chebyshev 2 of its vehicle's cell)."""
    if "hulks" not in doc:
        return []
    # Unguarded reads are safe: this runs only on a schema-valid file, and combat_rules.schema.json requires
    #   hulks:            "required": ["doc", "enabled", "immobilised", "footprint_m", "stop_armour", "burning"]
    #   hulks.burning:    "required": ["burn_s", "heat_cells", "row", "smoke"]
    #   hulks.burning.smoke: "required": ["radius_m", "build_s", "fade_s"]
    #   each footprint_m row: "required": ["length_m", "width_m"]
    # and the top level requires vehicle_damage, features (with hulk) and los.
    hk, where = doc["hulks"], "combat_rules.json: hulks"
    errors: list[str] = []
    for cls, row in hk["footprint_m"].items():                                           # 1
        if not row["length_m"] >= row["width_m"]:
            errors.append(f"{where}.footprint_m.{cls}: length_m {row['length_m']} is below width_m {row['width_m']}")
    crew = set(doc["vehicle_damage"]["crew"])                                            # 2
    for missing in sorted(crew - set(hk["footprint_m"])):
        errors.append(f"{where}.footprint_m has no row for vehicle class '{missing}' (vehicle_damage.crew has it)")
    for extra in sorted(set(hk["footprint_m"]) - crew):
        errors.append(f"{where}.footprint_m: '{extra}' is not a vehicle_damage.crew class")
    burn, smoke = hk["burning"]["burn_s"], hk["burning"]["smoke"]                        # 3
    if not smoke["build_s"] + smoke["fade_s"] <= burn:
        errors.append(f"{where}.burning.smoke: build_s {smoke['build_s']} + fade_s {smoke['fade_s']} "
                      f"exceeds burning.burn_s {burn}")
    if hk["immobilised"]:                                                                # 4
        peek_cells = doc["los"]["peek_cells"]
        if not peek_cells >= 2:
            errors.append(f"{where}.immobilised: needs los.peek_cells >= 2 (is {peek_cells}), or a live "
                          f"immobilised vehicle is hidden by its own hulk")
        if not doc["features"]["hulk"]["peek"]:
            errors.append(f"{where}.immobilised: needs features.hulk.peek true, or a live immobilised vehicle "
                          f"is hidden by its own hulk")
    return errors


def height_sight_errors(doc: dict) -> list[str]:
    """Cross-checks on combat_rules.json `height_sight` (#1322, docs/design/height-sight.md §2.1, §14 item 1). The
    block is optional (review lesson 61): absent, nothing is checked. The schema covers shapes, ranges and keys.

    1. stance_m: prone < crouched < standing, strictly.
    2. class_m: each class's hull_m <= sight_m (a hull-down vehicle shows its hull at or below its sights).
    3. class_m covers exactly the ground vehicle classes: not air and not uses_cover, the same set the
       vehicle_damage crew check uses (infantry and engineers take their heights from stance_m)."""
    if "height_sight" not in doc:
        return []
    hs, where = doc["height_sight"], "combat_rules.json: height_sight"
    errors: list[str] = []
    st = hs["stance_m"]
    for low, high in zip(STANCE_ORDER, STANCE_ORDER[1:]):                                # 1
        if not st[low] < st[high]:
            errors.append(f"{where}.stance_m: {low} {st[low]} must be below {high} {st[high]}")
    for cls, row in hs["class_m"].items():                                               # 2
        if not row["hull_m"] <= row["sight_m"]:
            errors.append(f"{where}.class_m.{cls}: hull_m {row['hull_m']} must not exceed sight_m {row['sight_m']}")
    vehicles = {c for c, uc in doc["unit_classes"].items() if not uc["air"] and not uc["uses_cover"]}  # 3
    for missing in sorted(vehicles - set(hs["class_m"])):
        errors.append(f"{where}.class_m has no row for ground vehicle class '{missing}'")
    for extra in sorted(set(hs["class_m"]) - vehicles):
        errors.append(f"{where}.class_m: '{extra}' is not a ground vehicle class")
    return errors


CARRIER_CLASSES = ("apc", "ifv")  # transport.md §18 check 1: the unit classes that may have seats


def transport_errors(doc: dict, units: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `transport` (#398, transport.md §18). The block is optional until
    the data lands (#399 adds it and its schema): absent, nothing is checked. `units` maps each units.csv id
    to its row (schema-typed: size is an integer).

    Check 2 uses the stricter reading of "one squad fits whole": every *rider* unit of the carrier's faction
    (a class with uses_cover and not air, transport.md §1), not only role `rifle`, so no squad the player
    may order to mount is refused for size alone (§4.1 rule 3)."""
    if "transport" not in doc:
        return []
    tr, where = doc["transport"], "combat_rules.json: transport"
    classes = doc["unit_classes"]  # schema $defs/classRow requires uses_cover and air
    riders: dict[str, list[tuple[str, int]]] = {}  # faction -> (unit id, size) of each rider unit, csv order
    for rid, row in units.items():
        # A unit whose class is not in unit_classes is skipped here: the units schema's class enum and
        # combat_rules_errors (unit_classes keys = that enum) already report it.
        rc = classes.get(row["class"])
        if rc is not None and rc["uses_cover"] and not rc["air"]:
            riders.setdefault(row["faction"], []).append((rid, row["size"]))
    errors: list[str] = []
    for u, seats in tr["seats"].items():
        label = f"{where}.seats.{u}"
        if u not in units:                                                               # 1
            errors.append(f"{label}: not a units.csv id")
            continue
        cls = units[u]["class"]
        if cls not in CARRIER_CLASSES:
            errors.append(f"{label}: is class '{cls}', not one of {list(CARRIER_CLASSES)}")
            continue
        for rid, size in riders.get(units[u]["faction"], []):                             # 2
            if size > seats:
                errors.append(f"{label}: {seats} seats cannot carry {rid} whole (size {size})")
    if not tr["board_radius_m"] < tr["ramp_offset_m"]:                                    # 3
        errors.append(f"{where}.board_radius_m {tr['board_radius_m']} must be below "
                      f"ramp_offset_m {tr['ramp_offset_m']}")
    return errors


def optics_errors(doc: dict, units: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `optics` (#421, combat.md §2.6). The block is optional until the
    data lands (#422 adds it and its schema): absent, nothing is checked. The schema owns each entry's shape
    (spot_range_m required, > 0, <= 2000; stationary_posture optional, > 0, <= 1; no other keys). `units`
    maps each units.csv id to its row.

    1. every key of optics.units is a units.csv id;
    2. that unit's class is not air (air units are outside ground spotting, combat.md §2.1). Stricter
       reading: a class that is not a unit_classes key cannot be shown to be ground, so it is an error too
       (unreachable on a valid data set: the units schema class enum = unit_classes keys)."""
    if "optics" not in doc:
        return []
    where = "combat_rules.json: optics.units"
    classes = doc["unit_classes"]  # schema $defs/classRow requires `air`
    errors: list[str] = []
    for u in doc["optics"]["units"]:
        label = f"{where}.{u}"
        if u not in units:                                                               # 1
            errors.append(f"{label}: not a units.csv id")
            continue
        cls = units[u].get("class")  # load_rows keeps schema-invalid rows too: never a KeyError here
        if cls not in classes:                                                           # 2
            errors.append(f"{label}: class '{cls}' is not a unit class")
        elif classes[cls]["air"]:
            errors.append(f"{label}: is class '{cls}', an air class (outside ground spotting)")
    return errors


ARC_VEHICLE_MOBILITY = ("wheeled", "tracked")  # arcs.md §2.5 check 1
ARC_TEAM_MOBILITY = "foot"                      # arcs.md §2.5 check 2


def arcs_errors(doc: dict, units: dict[str, dict], weapons: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `arcs` (#927, arcs.md §2.5), on a schema-valid file. The block is
    optional: absent, nothing is checked. The schema owns shapes and ranges, and "no weapon listed twice"
    (teams.*.weapons has uniqueItems). `units` maps each units.csv id to its row (weapons as a list, as
    load_rows coerces it); `weapons` maps each weapons.csv id to its row.

    1. every turrets key is a units.csv id with mobility wheeled or tracked, and a class that is not air
       (a class that is not a unit_classes key cannot be shown to be ground: an error too, as optics);
    2. every teams key is a units.csv id with mobility foot; each of its weapons is in that unit's weapons;
    3. every mortars key is a weapons.csv id with an indirect he.weapons row (one with setup_s: on a
       schema-valid file that is exactly delivery 'indirect', as heDirect has no setup_s)."""
    if "arcs" not in doc:
        return []
    arcs, where = doc["arcs"], "combat_rules.json: arcs"
    classes = doc["unit_classes"]  # schema $defs/classRow requires `air`
    errors: list[str] = []
    for u in arcs["turrets"]:                                                            # 1
        label = f"{where}.turrets.{u}"
        if u not in units:
            errors.append(f"{label}: not a units.csv id")
            continue
        mobility, cls = units[u].get("mobility"), units[u].get("class")  # load_rows keeps invalid rows too
        if mobility not in ARC_VEHICLE_MOBILITY:
            errors.append(f"{label}: has mobility '{mobility}', not one of {list(ARC_VEHICLE_MOBILITY)}")
        if cls not in classes:
            errors.append(f"{label}: class '{cls}' is not a unit class")
        elif classes[cls]["air"]:
            errors.append(f"{label}: is class '{cls}', an air class")
    for u, team in arcs["teams"].items():                                                # 2
        label = f"{where}.teams.{u}"
        if u not in units:
            errors.append(f"{label}: not a units.csv id")
            continue
        mobility = units[u].get("mobility")
        if mobility != ARC_TEAM_MOBILITY:
            errors.append(f"{label}: has mobility '{mobility}', not '{ARC_TEAM_MOBILITY}'")
        carried = units[u].get("weapons") or []
        for w in team["weapons"]:
            if w not in carried:
                errors.append(f"{label}.weapons: '{w}' is not one of the unit's weapons {list(carried)}")
    he_rows = doc["he"]["weapons"]
    for w in arcs["mortars"]:                                                            # 3
        label = f"{where}.mortars.{w}"
        if w not in weapons:
            errors.append(f"{label}: not a weapons.csv id")
        elif w not in he_rows or he_rows[w]["delivery"] != "indirect":  # only heIndirect rows have setup_s
            errors.append(f"{label}: has no indirect he.weapons row (one with setup_s)")
    return errors


BREACH_CLASS = "engineer"  # engineers.md §18 check 5: the only unit class that may carry breach.weapon


def blast_weapons(doc: dict) -> set[str]:
    """The weapons that need a vfx.json (and so audio.json) `blasts` entry: the combat_rules.json he.weapons
    keys, plus breach.weapon when the `breach` block is there (engineers.md §18 check 6, #446)."""
    keys = set(doc["he"]["weapons"])
    if "breach" in doc:
        keys.add(doc["breach"]["weapon"])
    return keys


def optional_blast_weapons(doc: dict) -> set[str]:
    """Weapons that may have a vfx.json (and so audio.json) `blasts` entry but need not: the hand grenade of
    destruction_v2.grenade.weapon (#850, #900). It is kind he but listed in he.not_yet (its numbers are
    destruction_v2.grenade), so it is not in blast_weapons(); without a row its blast draws as the fallback."""
    if "destruction_v2" in doc:
        return {doc["destruction_v2"]["grenade"]["weapon"]}
    return set()


def breach_errors(doc: dict, weapons: dict[str, dict], units: dict[str, dict]) -> list[str]:
    """Cross-checks on combat_rules.json `breach` and ai.levels.*.breach_max_m (#446, engineers.md §18). The
    block is optional until the data lands (#447 adds it, breach_max_m and their schema): absent, only the
    pairing below is checked. The schema owns each key's type and range. Check 6 (blasts) is blast_weapons(),
    which main() hands to vfx_errors; audio.json blasts must equal vfx.json's (audio_errors check 1).
    `weapons` and `units` map each weapons.csv and units.csv id to its row.

    Stricter reading (noted for design): the block and breach_max_m come together. A breach block needs
    breach_max_m in every AI level, and a level with breach_max_m needs the block (unreachable once #447's
    schema requires both, as "all keys required" says)."""
    levels, where = doc["ai"]["levels"], "combat_rules.json: breach"
    if "breach" not in doc:
        return [f"combat_rules.json: ai.levels.{n}.breach_max_m needs a breach block"
                for n, lv in levels.items() if "breach_max_m" in lv]
    errors = [f"combat_rules.json: ai.levels.{n} has no breach_max_m (needed with a breach block)"
              for n, lv in levels.items() if "breach_max_m" not in lv]
    b = doc["breach"]
    w = b["weapon"]
    if w not in weapons:                                                                 # 1
        errors.append(f"{where}.weapon: '{w}' is not a weapons.csv id")
    elif weapons[w].get("kind") != "he":  # load_rows keeps schema-invalid rows too: never a KeyError here
        errors.append(f"{where}.weapon: '{w}' is kind '{weapons[w].get('kind')}', not 'he'")
    if w in doc["he"]["weapons"]:
        errors.append(f"{where}.weapon: '{w}' is a he.weapons key (a breach charge has no delivery)")
    if not b["vehicle_hit_m"] <= b["inner_m"] < b["outer_m"] <= b["supp_radius_m"]:     # 2
        errors.append(f"{where}: needs vehicle_hit_m <= inner_m < outer_m <= supp_radius_m")
    if not b["standoff_m"] > b["outer_m"]:                                               # 3
        errors.append(f"{where}.standoff_m {b['standoff_m']} must be above outer_m {b['outer_m']} "
                      "(the squad at the stand point is out of its own blast)")
    if not b["give_up_s"] > b["place_s"]:                                                # 4
        errors.append(f"{where}.give_up_s {b['give_up_s']} must be above place_s {b['place_s']}")
    door = doc["garrison"]["door_radius_m"]  # schema: garrison and its door_radius_m are required
    if not b["reach_m"] >= door:
        errors.append(f"{where}.reach_m {b['reach_m']} must be at least garrison.door_radius_m {door}")
    for uid, u in units.items():                                                         # 5
        if w in (u.get("weapons") or []) and u.get("class") != BREACH_CLASS:
            errors.append(f"{where}.weapon: unit '{uid}' carries '{w}' but is class '{u.get('class')}', "
                          f"not '{BREACH_CLASS}'")
    if w in doc["building_damage"].get("structure_per_hit", {}):                         # 7 (key optional, #614)
        errors.append(f"{where}.weapon: '{w}' is a building_damage.structure_per_hit key "
                      "(breach.building_points already scores it)")
    return errors


def key_set_errors(where: str, keys, expected: set[str], what: str) -> list[str]:
    """One error per expected key that is missing and per key that is not expected, both sorted."""
    keys = set(keys)
    missing = [f"{where} has no entry for {what} '{k}'" for k in sorted(expected - keys)]
    extra = [f"{where}: '{k}' is not {what}" for k in sorted(keys - expected)]
    return missing + extra


# destruction.md §17 item 1 (#611): the classes with a props.json polygon type are found from props.json;
# these are the classes that exist whatever props.json says.
LINE_CLASSES = ("fence", "hedge", "wall")  # per-cell line states; each reads its base row from props.json or features.csv
CELL_CLASSES = ("forest", "ground")        # forest reads terrain.csv; ground only overlays
MOBILITIES = ("foot", "wheeled", "tracked")
TREE_CLASS = "tree"                        # #617: lone trees (map.json `trees`), optional class
SAM_KIND = "sam"                           # destruction.md §3.1: the matrix has no row for a weapon of this kind
BUILDING_STATES_BELOW = 4                  # destruction.md §3.1: building.holed_state is a state 0-3 (state 4 is the ruin)


def destruction_class_keys(props_doc: dict | None) -> set[str]:
    """The destruction.classes keys: the props.json polygon types, the line and cell classes, and building
    (destruction.md §17 item 1). Without a valid props.json the four shipped polygon types stand in."""
    polygons = {t for t, v in props_doc["props"].items() if v["shape"] == "polygon"} if props_doc is not None \
        else {"vehicle", "shed", "pile", "bales"}
    return polygons | set(LINE_CLASSES) | set(CELL_CLASSES) | {"building"}


def destruction_state_errors(where: str, name: str, cls: dict) -> list[str]:
    """Issue #611 check 3: unique ids, strictly ascending points, and crush, flip and then naming a state of
    the same class with a higher index (then: higher than its own state)."""
    errors: list[str] = []
    states = cls["states"]
    index: dict[str, int] = {}
    for i, st in enumerate(states):
        if st["id"] in index:
            errors.append(f"{where}.classes.{name}: state id '{st['id']}' appears twice")
        index.setdefault(st["id"], i)
    prev = None
    for st in states:
        if "points" in st:
            if prev is not None and not st["points"] > prev:
                errors.append(f"{where}.classes.{name}.{st['id']}: points {st['points']} must be above the "
                              f"previous threshold {prev}")
            prev = st["points"]
    for key in ("crush", "flip"):
        if key in cls and not index.get(cls[key], 0) > 0:
            errors.append(f"{where}.classes.{name}.{key}: '{cls[key]}' must be a state of {name} after state 0")
    for i, st in enumerate(states):
        if "then" in st and not index.get(st["then"], 0) > i:
            errors.append(f"{where}.classes.{name}.{st['id']}.then: '{st['then']}' must be a state of {name} "
                          f"after '{st['id']}'")
    return errors


def destruction_base_rows(props_doc: dict | None, features: dict[str, dict],
                          terrain: dict[str, dict] | None) -> dict[str, dict | None]:
    """The unchanged movement row of each class that has per-state rows (destruction.md §3.3): props.json for
    the props and fence, features.csv for hedge and wall, terrain.csv for forest. None: that table is not
    usable, so the class is skipped rather than reported."""
    rows: dict[str, dict | None] = dict(props_doc["props"]) if props_doc is not None else {}
    rows.update({"hedge": features.get("hedge"), "wall": features.get("wall"),
                 "forest": terrain.get("forest") if terrain is not None else None})
    return rows


def destruction_errors(doc: dict, weapons: dict[str, dict], props_doc: dict | None,
                       features: dict[str, dict], terrain: dict[str, dict] | None) -> list[str]:
    """Cross-checks on combat_rules.json `destruction` (#611, destruction.md §3, §17 item 1), on a schema-valid
    file. The block is optional until the sim loads it: absent, nothing is checked. `weapons`, `features` and
    `terrain` map weapons.csv ids, features.csv ids and terrain.csv classes to their rows; `props_doc` and
    `terrain` are None when props.json or terrain.csv is unusable (the checks that need them are skipped).
    The schema owns shapes and ranges, exclusive row/gone, lasts_s with then, and state 0 as only an id.
    Item 9 (a map prop's `state`) is map_checks.prop_state_errors, run from destruction_map_errors.
    Per-map checks (halves, caps) are map_checks.destruction_map_errors."""
    if "destruction" not in doc:
        return []
    errors: list[str] = []
    d, where = doc["destruction"], "combat_rules.json: destruction"
    expected = {w for w, row in weapons.items() if row.get("kind") != SAM_KIND}
    errors += key_set_errors(f"{where}.matrix", d["matrix"], expected, "a non-sam weapons.csv id")      # 1
    splash = set(doc["he"]["weapons"]) | ({doc["breach"]["weapon"]} if "breach" in doc else set())
    errors += key_set_errors(f"{where}.splash_cells", d["splash_cells"], splash,                        # 2
                             "a he.weapons key or breach.weapon")
    classes = d["classes"]
    # tree (#617, lone trees) is optional: a map without a `trees` array needs no tree class.
    allowed = destruction_class_keys(props_doc) | ({TREE_CLASS} & set(classes))
    errors += key_set_errors(f"{where}.classes", classes, allowed,
                             "a props.json polygon type or destruction class")
    base = destruction_base_rows(props_doc, features, terrain)
    polygon_types = ({t for t, v in props_doc["props"].items() if v["shape"] == "polygon"}
                     if props_doc is not None else set())
    for name, cls in classes.items():
        if "states" in cls:
            errors += destruction_state_errors(where, name, cls)                                        # 3
        if "flip" in cls and name != "vehicle":                                                          # 4
            errors.append(f"{where}.classes.{name}: flip is only for vehicle")
        if (name in polygon_types or name in ("forest", TREE_CLASS)) and "crush" not in cls:
            errors.append(f"{where}.classes.{name}: needs a crush state")
        row0 = base.get(name)                                                                            # 5
        for st in cls.get("states", []):
            for mob in MOBILITIES:
                key = f"mult_{mob}"
                if "row" in st and row0 is not None and row0.get(key, 0) > 0 and not st["row"][key] > 0:
                    errors.append(f"{where}.classes.{name}.{st['id']}.row.{key}: {st['row'][key]} blocks a "
                                  f"class that is passable ({row0[key]}) as built (passability never shrinks)")
    for st in classes.get(TREE_CLASS, {}).get("states", []):                                           # 10 (#617)
        for key in ("mult_foot", "mult_tracked"):  # a lone tree has no base row: only wheels may be closed
            if "row" in st and not st["row"][key] > 0:
                errors.append(f"{where}.classes.{TREE_CLASS}.{st['id']}.row.{key}: {st['row'][key]} blocks a "
                              "lone tree's cell (only mult_wheeled may be 0)")
    holed = classes["building"]["holed_state"] if "building" in classes else None                       # 6
    n_states = len(doc["building_damage"]["states"])
    if holed is not None and not 0 <= holed < min(n_states, BUILDING_STATES_BELOW):
        errors.append(f"{where}.classes.building.holed_state {holed} must be a building_damage state "
                      f"below {BUILDING_STATES_BELOW}")
    return errors


RAM_MOBILITY = "tracked"  # destruction-v2.md: only tracked hulls ram (issue #847 check 4)


def destruction_v2_errors(doc: dict, weapons: dict[str, dict], units: dict[str, dict],
                          unit_classes: list[str], terrain_classes: list[str]) -> list[str]:
    """Cross-checks on combat_rules.json `destruction_v2` (#847, destruction-v2.md §15 item 1), on a schema-valid
    file. The block is optional: absent, nothing is checked (check 8). `weapons` and `units` map weapons.csv and
    units.csv ids to their rows; `unit_classes` and `terrain_classes` are the schema enums. The schema owns each
    key's type and range; these checks need other blocks or files. `garrison` is schema-required; `destruction` is
    optional, so the checks that read it (3: the matrix row, 5: the ground states) are skipped without it."""
    if "destruction_v2" not in doc:
        return []
    v, where = doc["destruction_v2"], "combat_rules.json: destruction_v2"
    errors: list[str] = []
    s, r = v["section"], v["roof"]                                                                  # 1
    if not s["holed_points"] < s["breached_points"]:
        errors.append(f"{where}.section.holed_points {s['holed_points']} must be below breached_points "
                      f"{s['breached_points']}")
    if not s["holed_state"] <= s["breached_state"]:
        errors.append(f"{where}.section.holed_state {s['holed_state']} must not be above breached_state "
                      f"{s['breached_state']}")
    if not r["holed_points"] < r["open_points"]:
        errors.append(f"{where}.roof.holed_points {r['holed_points']} must be below open_points {r['open_points']}")
    g = v["grenade"]                                                                                # 2
    if not g["min_range_m"] < g["throw_range_m"]:
        errors.append(f"{where}.grenade.min_range_m {g['min_range_m']} must be below throw_range_m "
                      f"{g['throw_range_m']}")
    if not g["inner_m"] < g["outer_m"]:
        errors.append(f"{where}.grenade.inner_m {g['inner_m']} must be below outer_m {g['outer_m']}")
    if len(g["in_window"]) != g["max_floor"] + 1:
        errors.append(f"{where}.grenade.in_window has {len(g['in_window'])} entries, needs max_floor + 1 = "
                      f"{g['max_floor'] + 1} (one per floor from the ground floor)")
    max_floors = doc["garrison"]["max_floors"]  # schema: garrison and its max_floors are required
    if not g["max_floor"] < max_floors:
        errors.append(f"{where}.grenade.max_floor {g['max_floor']} must be below garrison.max_floors {max_floors}")
    w = g["weapon"]                                                                                 # 3
    if w in weapons:  # the grenade's weapons.csv row comes with its sim issue; until then nothing to check
        if weapons[w].get("kind") != "he":
            errors.append(f"{where}.grenade.weapon: '{w}' is kind '{weapons[w].get('kind')}', not 'he'")
        if "destruction" in doc and w not in doc["destruction"]["matrix"]:
            errors.append(f"{where}.grenade.weapon: '{w}' has no destruction.matrix row")
    for cls in v["ram"]["classes"]:                                                                 # 4
        if cls not in unit_classes:
            errors.append(f"{where}.ram.classes: '{cls}' is not a units.csv class")
            continue
        for uid, u in sorted(units.items()):
            if u.get("class") == cls and u.get("mobility") != RAM_MOBILITY:
                errors.append(f"{where}.ram.classes: '{cls}' unit '{uid}' has mobility '{u.get('mobility')}', "
                              f"not '{RAM_MOBILITY}'")
    ground = doc.get("destruction", {}).get("classes", {}).get("ground")                            # 5
    if ground is not None:
        errors += key_set_errors(f"{where}.ground.crater_cm", v["ground"]["crater_cm"],
                                 {st["id"] for st in ground["states"][1:]},
                                 "a destruction.classes.ground state after the first")
    ruts = v["ruts"]                                                                                # 6
    errors += key_set_errors(f"{where}.ruts.terrain_pct", ruts["terrain_pct"], set(terrain_classes),
                             "a terrain.csv class")
    graded = ruts["states"][1:]  # state 0 is only an id
    for prev, st in zip(graded, graded[1:]):
        if not st["points"] > prev["points"]:
            errors.append(f"{where}.ruts.states.{st['id']}: points {st['points']} must be above the previous "
                          f"threshold {prev['points']}")
    overlays = [("ground.spill", v["ground"]["spill"])] + [(f"ruts.states.{st['id']}", st)          # 7
                                                           for st in ruts["states"][1:]]
    for label, row in overlays:
        for mob in MOBILITIES:
            key = f"mult_{mob}"
            if not row[key] > 0:
                errors.append(f"{where}.{label}.{key}: {row[key]} blocks the cell (passability never shrinks)")
    return errors


def vfx_errors(doc: dict, weapon_ids: set[str], surface_ids: set[str], he_weapons: set[str] | None,
               smoke_keys: set[str] | None, faction_ids: set[str] | None,
               optional_blasts: set[str] = frozenset(), weather_presets: set[str] | None = None) -> list[str]:
    """Cross-checks on a schema-valid data/vfx.json (#245, docs/design/combat-vfx.md; #255). `surface_ids`
    is the terrain classes plus the features.csv ids. `he_weapons` and `smoke_keys` (blast_weapons(): the
    combat_rules.json he.weapons keys and breach.weapon; smoke.sources plus smoke.shells keys) are None when
    combat_rules.json failed its schema, and `faction_ids` when factions.json did: those checks are skipped
    rather than report every key. `optional_blasts` (optional_blast_weapons()) may have a blasts entry.
    `weather_presets` is the combat_rules.json weather.presets keys, None when that file has no weather block
    or failed its schema (#1118).
    """
    errors: list[str] = []
    w = "vfx.json"
    if "destruction" not in doc:                                                                      # 1 (#611)
        errors.append(f"{w}: no destruction block (destruction.md §16)")
    errors += key_set_errors(f"{w}: weapons", doc["weapons"], weapon_ids, "a weapons.csv id")         # 2
    for wid, cls in doc["weapons"].items():                                                           # 3
        if cls not in doc["weapon_classes"]:
            errors.append(f"{w}: weapons.{wid}: '{cls}' is not a weapon_classes key")
    for cls, row in doc["weapon_classes"].items():                                                    # 4
        if row["tracer_every"] > 0 and row["tracer"] is None:
            errors.append(f"{w}: weapon_classes.{cls}: tracer_every {row['tracer_every']} needs a tracer")
    errors += key_set_errors(f"{w}: surfaces", doc["surfaces"], surface_ids,                          # 5
                             "a terrain class or features.csv id")
    if he_weapons is not None:                                                                        # 6
        present = set(doc["blasts"]) & set(optional_blasts)
        errors += key_set_errors(f"{w}: blasts", doc["blasts"], he_weapons | present,
                                 "a combat_rules.json he weapon, breach.weapon or the grenade weapon")
    if smoke_keys is not None:                                                                        # 7
        errors += key_set_errors(f"{w}: smoke", doc["smoke"], smoke_keys,
                                 "a combat_rules.json smoke source or shell")
    if faction_ids is not None:                                                                       # 8
        errors += key_set_errors(f"{w}: tracer_colours", doc["tracer_colours"], faction_ids, "a faction")
    cam = doc["camera"]                                                                               # 9
    if not cam["close_max_m"] < cam["far_min_m"]:
        errors.append(f"{w}: camera.close_max_m {cam['close_max_m']} must be below far_min_m {cam['far_min_m']}")
    if not cam["shake_full_below_m"] < cam["shake_none_above_m"]:
        errors.append(f"{w}: camera.shake_full_below_m {cam['shake_full_below_m']} must be below "
                      f"shake_none_above_m {cam['shake_none_above_m']}")
    read = doc["readability"]                                                                         # 10
    streak_px, tracer_px = read["unseen_streak"]["min_width_px"], read["tracer_min_width_px"]
    if streak_px > tracer_px:  # the unseen streak is a faint hint, never bolder than a tracer (§3.4, §7.5)
        errors.append(f"{w}: readability.unseen_streak.min_width_px {streak_px} must not exceed "
                      f"tracer_min_width_px {tracer_px}")
    weight = read["distance"]["weight"]                                                               # 11
    if not weight["blast"] <= weight["secondary"] <= weight["primary"]:  # blasts are sized by §5 already
        errors.append(f"{w}: readability.distance.weight must be blast <= secondary <= primary, got "
                      f"blast {weight['blast']}, secondary {weight['secondary']}, primary {weight['primary']}")
    if weather_presets is not None and "weather" in doc:                                              # 12 (#1118)
        # Unreal draws a preset with no look as engine defaults (no tint, no rain): every sim preset needs one.
        errors += key_set_errors(f"{w}: weather.presets", doc["weather"]["presets"], weather_presets,
                                 "a combat_rules.json weather preset")
    return errors


# How each use of an audio.json set must look (#352, the issue's check 3): (layered, loop, categories). None
# categories are not checked: the issue names none for hits and smoke (their sets are impacts, blasts or launches).
AUDIO_SET_ROLES = {
    "weapon": (True, False, {"shots", "launches"}),
    "crack": (False, False, {"cracks"}),
    "surface": (False, False, {"impacts"}),
    "hit": (False, False, None),
    "blast": (True, False, {"blasts"}),
    "debris": (False, False, {"blasts"}),
    "smoke": (False, False, None),
    "incoming": (False, False, {"incoming"}),
    "engine": (False, True, {"vehicles"}),
    "tracks": (False, True, {"vehicles"}),
    "wind": (False, True, {"wind"}),
    "birds": (False, True, {"ambience"}),
    "battle_bed": (False, True, {"battle_bed"}),
    "bed": (False, True, {"ambience"}),
}


def audio_set_uses(doc: dict) -> list[tuple[str, str, str]]:
    """Every place audio.json names a set, in file order: (where, set, role in AUDIO_SET_ROLES)."""
    uses = []
    for cls, row in doc["weapon_classes"].items():
        if row is not None:  # null = a silent class (none)
            uses.append((f"weapon_classes.{cls}.set", row["set"], "weapon"))
            if row["crack"] is not None:
                uses.append((f"weapon_classes.{cls}.crack.set", row["crack"]["set"], "crack"))
    uses += [(f"surfaces.{k}", s, "surface") for k, s in doc["surfaces"].items()]
    uses += [(f"hits.{k}.set", v["set"], "hit") for k, v in doc["hits"].items()]
    uses += [(f"blasts.{k}.set", v["set"], "blast") for k, v in doc["blasts"].items()]
    uses.append(("debris.set", doc["debris"]["set"], "debris"))
    uses += [(f"smoke.{k}.set", v["set"], "smoke") for k, v in doc["smoke"].items()]
    uses += [(f"incoming.{k}.set", v["set"], "incoming") for k, v in doc["incoming"].items()]
    for k, c in doc["vehicles"]["chassis"].items():
        uses.append((f"vehicles.chassis.{k}.engine", c["engine"], "engine"))
        if c["tracks"] is not None:  # null = wheeled, no tracks voice
            uses.append((f"vehicles.chassis.{k}.tracks", c["tracks"], "tracks"))
    amb = doc["ambience"]
    uses += [(f"ambience.{k}.set", amb[k]["set"], role)
             for k, role in (("wind", "wind"), ("birds", "birds"), ("battle_bed", "battle_bed"))]
    uses += [(f"ambience.beds.{k}.set", v["set"], "bed") for k, v in amb["beds"].items()]
    return uses


def audio_errors(doc: dict, vfx: dict | None) -> list[str]:
    """Cross-checks on a schema-valid data/audio.json (#321, docs/design/combat-audio.md; #352). `vfx` is a
    schema-valid data/vfx.json, or None when it failed its schema: the checks against it are then skipped."""
    errors: list[str] = []
    w = "audio.json"
    if vfx is not None:                                                                               # 1
        for section in ("weapon_classes", "surfaces", "blasts", "smoke"):
            errors += key_set_errors(f"{w}: {section}", doc[section], set(vfx[section]),
                                     f"a vfx.json {section} key")
        errors += [f"{w}: incoming.{k}: '{k}' is not a vfx.json weapon_classes key"
                   for k in doc["incoming"] if k not in vfx["weapon_classes"]]
    sets, uses = doc["sets"], audio_set_uses(doc)
    for where, name, role in uses:                                                                    # 2, 3
        if name not in sets:
            errors.append(f"{w}: {where}: '{name}' is not a sets key")
            continue
        s, (layered, loop, categories) = sets[name], AUDIO_SET_ROLES[role]
        if s["layered"] != layered:
            errors.append(f"{w}: {where}: set '{name}' must have layered {str(layered).lower()}")
        if s["loop"] != loop:
            errors.append(f"{w}: {where}: set '{name}' must have loop {str(loop).lower()}")
        if categories is not None and s["category"] not in categories:
            errors.append(f"{w}: {where}: set '{name}' category '{s['category']}' must be "
                          + " or ".join(f"'{c}'" for c in sorted(categories)))
    used = {name for _, name, _ in uses}
    errors += [f"{w}: sets.{name} is not used anywhere" for name in sets if name not in used]
    ranged = [(f"weapon_classes.{k}", v) for k, v in doc["weapon_classes"].items() if v is not None]
    for where, v in ranged + [(f"blasts.{k}", v) for k, v in doc["blasts"].items()]:                  # 4
        steps = v["layers_m"] + [v["max_m"]]
        if any(not a < b for a, b in zip(steps, steps[1:])):
            errors.append(f"{w}: {where}: layers_m {v['layers_m']} and max_m {v['max_m']} must rise")
    anchors = doc["mix"]["anchors_m"]
    if any(not a < b for a, b in zip(anchors, anchors[1:])):
        errors.append(f"{w}: mix.anchors_m {anchors} must rise")
    chassis = doc["vehicles"]["chassis"]                                                              # 5
    for cls, pick in doc["vehicles"]["by_class"].items():
        errors += [f"{w}: vehicles.by_class.{cls}.{mob}: '{c}' is not a vehicles.chassis key"
                   for mob, c in pick.items() if c not in chassis]
    for k, c in chassis.items():
        if c["full_pitch"] < c["idle_pitch"]:
            errors.append(f"{w}: vehicles.chassis.{k}: full_pitch {c['full_pitch']} is below "
                          f"idle_pitch {c['idle_pitch']}")
    bed_of: dict[str, str] = {}                                                                       # 6
    for bed, v in doc["ambience"]["beds"].items():
        for surface in v["surfaces"]:
            if vfx is not None and surface not in vfx["surfaces"]:
                errors.append(f"{w}: ambience.beds.{bed}.surfaces: '{surface}' is not a vfx.json surfaces key")
            if surface in bed_of:
                errors.append(f"{w}: ambience.beds.{bed}.surfaces: '{surface}' is already in bed "
                              f"'{bed_of[surface]}'")
            else:
                bed_of[surface] = bed
    budget = doc["budget"]                                                                            # 7
    total = sum(budget["voices"].values())
    if total > budget["real_voices"]:
        errors.append(f"{w}: budget.voices add up to {total}, above real_voices {budget['real_voices']}")
    return errors


def audio_sources_errors(doc: dict, set_names: set[str] | None) -> list[str]:
    """Cross-checks on a schema-valid data/audio_sources.json (#321 section 12; #352, check 8). `set_names`
    is the audio.json sets keys, or None when audio.json failed its schema (that check is then skipped)."""
    errors: list[str] = []
    w, seen = "audio_sources.json", {}
    for i, f in enumerate(doc["files"]):
        if set_names is not None and f["set"] not in set_names:
            errors.append(f"{w}: files/{i}: set '{f['set']}' is not an audio.json sets key")
        if f["licence"] not in doc["licences"]:
            errors.append(f"{w}: files/{i}: licence '{f['licence']}' is not a licences key")
        url = f["url"]
        if url is not None:  # null = made by the project (metasound), no page
            if url in seen:
                errors.append(f"{w}: files/{i}: url {url} is already files/{seen[url]}")
            else:
                seen[url] = i
    return errors


def main() -> int:
    errors: list[str] = []
    factions_doc = load_json(DATA / "factions.json", errors)
    faction_schema_errors = (schema_errors("factions.json", factions_doc, "factions.schema.json")
                             if factions_doc is not None else [])
    errors.extend(faction_schema_errors)
    # factions.json loaded and schema-clean: gates every faction cross-check below
    factions_ok = factions_doc is not None and not faction_schema_errors
    # Cross-checks assume the schema shape (dicts, string colours); skip them if the schema already failed,
    # so a malformed file is reported instead of crashing the validator.
    factions = factions_doc.get("factions", []) if factions_ok else []
    ids = [f["id"] for f in factions]
    for dup in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"factions.json: duplicate id '{dup}'")
    for key, label in (("colour", "UI colour"), ("id_colour", "ID marking colour")):
        colours = [(f["art"] if key == "id_colour" else f)[key].upper() for f in factions]
        for dup in {c for c in colours if colours.count(c) > 1}:
            errors.append(f"factions.json: two factions share {label} {dup}")
    faction_ids = set(ids)
    for f in factions:
        if BANNED.search(f["name"]):
            errors.append(f"factions.json: '{f['name']}' uses a real name (ADR-0008)")

    weapons = load_rows("weapons.csv", "weapons.schema.json", errors)
    units = load_rows("units.csv", "units.schema.json", errors)
    weapon_ids = {w["id"] for w in weapons}

    # Terrain rules (#20) and formations (#76, #102; Auto has no row): one row per enum value, so the
    # sim never falls back to a default it would have to hard-code.
    rule_tables, table_ok = [], []
    for csv_name, schema_name, key in (("terrain.csv", "terrain.schema.json", "class"),
                                       ("mobility.csv", "mobility.schema.json", "id"),
                                       ("formations.csv", "formations.schema.json", "id")):
        rows, ok = load_complete_table(csv_name, schema_name, key, errors)
        rule_tables.append(rows)
        table_ok.append(ok)
    rule_counts = [len(t) for t in rule_tables]
    # Door cells (garrison and dressing checks) need every terrain class's mult_foot: with a partial table they
    # would report doors that are not wrong, so those checks wait for a clean terrain.csv (#254 review).
    mult_foot = {r["class"]: r["mult_foot"] for r in rule_tables[0]} if table_ok[0] else None

    for u in units:
        if factions_ok and u.get("faction") not in faction_ids:  # else factions are unknown, not wrong
            errors.append(f"units.csv: {u.get('id')}: unknown faction '{u.get('faction')}'")
        for w in u.get("weapons", []):
            if w not in weapon_ids:
                errors.append(f"units.csv: {u.get('id')}: unknown weapon '{w}'")
        if u.get("speed_offroad_kmh", 0) > u.get("speed_road_kmh", 0):
            errors.append(f"units.csv: {u.get('id')}: off-road speed exceeds road speed")

    if factions_ok:
        core_roles = factions_doc["setting"]["core_roles"]
        role_enum = load_schema("units.schema.json")["properties"]["role"]["enum"]
        for r in core_roles:
            if r not in role_enum:
                errors.append(f"factions.json: setting.core_roles: '{r}' is not a unit role")
        errors.extend(role_gaps(units, ids, core_roles))

    # Combat rules (#72): LOS, spotting, cover, suppression. Cross-checks only run on a schema-valid file.
    rules_doc = load_json(DATA / "combat_rules.json", errors)
    rules_schema_errors = ["(not loaded)"] if rules_doc is None else schema_errors(
        "combat_rules.json", rules_doc, "combat_rules.schema.json")
    if rules_doc is not None:
        errors.extend(rules_schema_errors)
    if not rules_schema_errors:
        errors.extend(combat_rules_errors(
            rules_doc,
            load_schema("terrain.schema.json")["properties"]["class"]["enum"],
            load_schema("units.schema.json")["properties"]["class"]["enum"]))
        errors.extend(vehicle_damage_errors(rules_doc, {w["id"]: w.get("kind") for w in weapons},
                                            faction_ids if factions_ok else None, {u["id"]: u for u in units}))
        errors.extend(he_errors(rules_doc, {w["id"]: w for w in weapons}))
        errors.extend(smoke_errors(rules_doc, {u["id"]: u.get("class") for u in units}))
        errors.extend(ai_errors(rules_doc))
        errors.extend(garrison_errors(rules_doc))
        errors.extend(blast_dust_errors(rules_doc, load_schema("terrain.schema.json")["properties"]["class"]["enum"]))
        errors.extend(building_damage_errors(rules_doc))
        errors.extend(building_fire_errors(rules_doc))
        errors.extend(missiles_errors(rules_doc, {w["id"]: w for w in weapons}))
        errors.extend(height_sight_errors(rules_doc))  # #1322
        errors.extend(hulks_errors(rules_doc))  # #1334
        errors.extend(transport_errors(rules_doc, {u["id"]: u for u in units}))
        errors.extend(optics_errors(rules_doc, {u["id"]: u for u in units}))
        errors.extend(arcs_errors(rules_doc, {u["id"]: u for u in units}, {w["id"]: w for w in weapons}))
        errors.extend(breach_errors(rules_doc, {w["id"]: w for w in weapons}, {u["id"]: u for u in units}))
        errors.extend(destruction_v2_errors(
            rules_doc, {w["id"]: w for w in weapons}, {u["id"]: u for u in units},
            load_schema("units.schema.json")["properties"]["class"]["enum"],
            load_schema("terrain.schema.json")["properties"]["class"]["enum"]))

    # Map features (#73, #92): one row per feature type in combat_rules.json, and nothing else.
    feature_rows = load_rows("features.csv", "features.schema.json", errors)
    if not rules_schema_errors:
        csv_ids, rule_ids = {r["id"] for r in feature_rows}, set(rules_doc["features"])
        for missing in sorted(rule_ids - csv_ids):
            errors.append(f"features.csv: no row for feature '{missing}' (combat_rules.json features)")
        for extra in sorted(csv_ids - rule_ids):
            errors.append(f"features.csv: '{extra}' is not a feature in combat_rules.json")

    # Map props (#248, #273): five prop types a map may place as small features (docs/design/props.md).
    props_doc = load_json(DATA / "props.json", errors)
    props_schema_errors = ["(not loaded)"] if props_doc is None else schema_errors(
        "props.json", props_doc, "props.schema.json")
    if props_doc is not None:
        errors.extend(props_schema_errors)
    props_ok = not props_schema_errors
    if not rules_schema_errors:  # destruction.md §17 item 1 (#611): needs props.json, features.csv, terrain.csv
        errors.extend(destruction_errors(
            rules_doc, {w["id"]: w for w in weapons}, props_doc if props_ok else None,
            {r["id"]: r for r in feature_rows}, {r["class"]: r for r in rule_tables[0]} if table_ok[0] else None))

    # Construction records (#706, #711): what building parts are made of. Map and dressing checks below need it.
    constructions_doc = load_json(DATA / map_checks.CONSTRUCTIONS_FILE, errors)
    constructions_schema_errors = ["(not loaded)"] if constructions_doc is None else schema_errors(
        map_checks.CONSTRUCTIONS_FILE, constructions_doc, "constructions.schema.json")
    if constructions_doc is not None:
        errors.extend(constructions_schema_errors)
    constructions_ok = not constructions_schema_errors  # else its keys are unknown, not wrong
    if constructions_ok:
        errors.extend(constructions_errors(constructions_doc))

    # Scenario weather names presets of combat_rules.json (#937): unknown (None) if that file is unusable.
    weather_presets = (None if rules_schema_errors
                       else set(rules_doc.get("weather", {}).get("presets", {})))
    # Maps and their scenarios (#73, #92): data/maps/<id>/map.json + scenario_<name>.json.
    map_count = scenario_count = battle_count = 0
    unit_faction = {u["id"]: u.get("faction") for u in units}
    unit_rows = {u["id"]: u for u in units}
    for folder in sorted(p for p in (DATA / "maps").iterdir() if p.is_dir()) if (DATA / "maps").is_dir() else []:
        map_count += 1
        m = load_json(folder / "map.json", errors)
        if m is None:
            continue
        map_schema_errors = schema_errors(f"maps/{folder.name}/map.json", m, "map.schema.json")
        errors.extend(map_schema_errors)
        if map_schema_errors:
            continue
        errors.extend(map_checks.map_errors(m, folder.name))
        errors.extend(map_checks.geo_errors(m, folder.name))  # georeference (#303)
        if not rules_schema_errors and mult_foot is not None:  # garrison rules give floors and capacity
            errors.extend(map_checks.garrison_map_errors(m, folder.name, rules_doc["garrison"], mult_foot))
        if constructions_ok:  # #711 checks 3-5
            errors.extend(map_checks.construction_map_errors(m, folder.name, constructions_doc))
        if props_ok:
            errors.extend(map_checks.props_map_errors(m, folder.name, props_doc))
        if not rules_schema_errors and "destruction" in rules_doc:  # halves and caps (#611)
            errors.extend(map_checks.destruction_map_errors(m, folder.name, rules_doc))
        # Dressing plan (#244, #252): optional, presentation only, but it must name real map entries and doors.
        dressing_ok, dressing = True, None
        if (folder / "dressing.json").is_file():
            dressing = load_json(folder / "dressing.json", errors)
            dressing_ok = dressing is not None
            if dressing is not None:
                d_errors = schema_errors(f"maps/{folder.name}/dressing.json", dressing, "dressing.schema.json")
                errors.extend(d_errors)
                dressing_ok = not d_errors
                if not d_errors and mult_foot is not None:
                    errors.extend(map_checks.dressing_errors(dressing, folder.name, m, mult_foot))
                if not d_errors and constructions_ok:  # #711 check 6
                    errors.extend(map_checks.construction_dressing_errors(dressing, folder.name, constructions_doc))
        if dressing_ok:  # a broken dressing.json is reported above; its assets are unknown, not wrong
            errors.extend(map_checks.props_asset_errors(m, folder.name, dressing))
            errors.extend(map_checks.tree_map_errors(m, folder.name, dressing))  # lone trees (#617)
        cells = map_checks.feature_cells(m)
        for sfile in sorted(folder.glob("scenario_*.json")):
            scenario_count += 1
            s = load_json(sfile, errors)
            if s is None:
                continue
            s_errors = schema_errors(f"maps/{folder.name}/{sfile.name}", s, "scenario.schema.json")
            errors.extend(s_errors)
            if not s_errors:
                errors.extend(map_checks.scenario_errors(
                    s, sfile.stem.removeprefix("scenario_"), folder.name, m, faction_ids, unit_faction))
                errors.extend(map_checks.spawn_feature_errors(s, sfile.stem.removeprefix("scenario_"), folder.name,
                                                              cells))
                errors.extend(scenario_weather_errors(s, f"maps/{folder.name}/{sfile.name}", weather_presets))
                errors.extend(map_checks.crossing_errors(s, sfile.stem.removeprefix("scenario_"), folder.name, m,
                                                         unit_rows))  # #1254, crossing.md §10
        # Campaign battle files (#270): the schema, then of the cross-checks only buildings[] so far (#296);
        # the other battle-file cross-checks (campaign-battles.md §12.2) are #281. `m` is loaded and
        # schema-valid here: a bad map.json `continue`s above, before its scenarios and battles.
        for bfile in sorted(folder.glob("battle_*.json")):
            battle_count += 1
            b = load_json(bfile, errors)
            if b is None:
                continue
            b_errors = schema_errors(f"maps/{folder.name}/{bfile.name}", b, "battle.schema.json")
            errors.extend(b_errors)
            if not b_errors:
                errors.extend(map_checks.battle_building_errors(b, bfile.name, folder.name, m))

    # Combat effects (#245, #255): presentation only (Unreal reads it, simcore never does), but every key
    # must name a real weapon, surface, blast, smoke and faction so no effect silently falls back.
    vfx_doc = load_json(DATA / "vfx.json", errors)
    if vfx_doc is not None:
        vfx_schema_errors = schema_errors("vfx.json", vfx_doc, "vfx.schema.json")
        errors.extend(vfx_schema_errors)
        if not vfx_schema_errors:
            rules_ok = not rules_schema_errors
            errors.extend(vfx_errors(
                vfx_doc, weapon_ids,
                set(load_schema("terrain.schema.json")["properties"]["class"]["enum"]) | {r["id"] for r in feature_rows},
                blast_weapons(rules_doc) if rules_ok else None,
                set(rules_doc["smoke"]["sources"]) | set(rules_doc["smoke"]["shells"]) if rules_ok else None,
                faction_ids if factions_ok else None,
                optional_blast_weapons(rules_doc) if rules_ok else set(),
                weather_presets if rules_ok and "weather" in rules_doc else None))

    # Combat audio (#321, #352): presentation only, like vfx.json. Keys follow vfx.json, every set named must
    # exist and fit its use, and every source file names a real set and licence. A check against a file that
    # failed its own schema is skipped (its keys are unknown, not wrong).
    vfx_ok = vfx_doc is not None and not vfx_schema_errors
    audio_doc = load_json(DATA / "audio.json", errors)
    audio_ok = False
    if audio_doc is not None:
        audio_schema_errors = schema_errors("audio.json", audio_doc, "audio.schema.json")
        errors.extend(audio_schema_errors)
        audio_ok = not audio_schema_errors
        if audio_ok:
            errors.extend(audio_errors(audio_doc, vfx_doc if vfx_ok else None))
    sources_doc = load_json(DATA / "audio_sources.json", errors)
    if sources_doc is not None:
        sources_schema_errors = schema_errors("audio_sources.json", sources_doc, "audio_sources.schema.json")
        errors.extend(sources_schema_errors)
        if not sources_schema_errors:
            errors.extend(audio_sources_errors(sources_doc, set(audio_doc["sets"]) if audio_ok else None))

    if errors:
        print("Data validation FAILED:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"Data OK: {len(faction_ids)} factions, {len(weapons)} weapons, {len(units)} units, "
          f"{rule_counts[0]} terrain classes, {rule_counts[1]} mobility classes, {rule_counts[2]} formations, "
          f"combat rules v{(rules_doc or {}).get('version')}, {len(feature_rows)} map features, "
          f"{len((props_doc or {}).get('props', {}))} prop types, "
          f"{len(audio_doc['sets'])} audio sets, {len(sources_doc['files'])} audio source files, "
          f"{map_count} map(s), {scenario_count} scenario(s), {battle_count} battle(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
