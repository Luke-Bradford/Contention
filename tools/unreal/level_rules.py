"""The rules of level_rig.py that need no editor, kept apart so they have tests (test_level_rules.py): what an
emptied level keeps, how many post-process volumes a level must hold, and which exposure a look table asks for.
Plain Python, no Unreal.
"""
# The actors an emptied level keeps, by the exact name of their class: its world settings and its default builder
# brush. Exact, because every volume (a PostProcessVolume among them) is a subclass of Brush: sparing "any Brush"
# left one more unbound post-process volume in the level on every rebuild (#507).
KEPT_CLASSES = ("WorldSettings", "Brush")
POST_PROCESS_VOLUMES = 1   # per level, no more and no fewer: the one level_rig.spawn_lighting makes


def kept_when_emptied(class_name):
    """True when an actor of exactly this class stays in a level that is being emptied."""
    return class_name in KEPT_CLASSES


def count_by_class(class_names):
    """{class name: how many} of the given class names (what an emptying removed, or could not remove)."""
    counts = {}
    for name in class_names:
        counts[name] = counts.get(name, 0) + 1
    return counts


def counts_text(counts):
    return ", ".join(f"{count} {name}" for name, count in sorted(counts.items())) or "nothing"


def colour_bytes(rgb):
    """{"r", "g", "b"} in 0..255 from (r, g, b) in 0..1, in that order, for a colour built by keyword (unreal.Color's
    positional order is b, g, r, a: #485). Raises ValueError for anything but three numbers in 0..1."""
    values = list(rgb)
    if len(values) != 3 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.0 <= v <= 1.0
                               for v in values):
        raise ValueError(f"expected (r, g, b), each in 0..1, got {rgb!r}")
    return dict(zip("rgb", (round(v * 255) for v in values)))


def volume_problem(map_path, count):
    """None, or why a level with `count` post-process volumes must not be saved. Exactly one is right (#517): two
    unbound volumes blend, and neither's numbers are then the level's; with none, the level's look table reaches
    nothing and the frame is the engine's defaults."""
    if count != POST_PROCESS_VOLUMES:
        return (f"{map_path} holds {count} post-process volumes, expected exactly {POST_PROCESS_VOLUMES}: "
                "rebuild it with its setup script")
    return None


def exposure(look):
    """The exposure a look table asks for, as {"method": "manual" | "histogram", "bias": stops, and for histogram
    "min_ev", "max_ev"}. With "exposure_fixed" the level has one fixed exposure and the table's exposure_bias and EV
    limits are not used at all: they are not in the result, so they cannot be written to the volume."""
    if "exposure_fixed" in look:
        return {"method": "manual", "bias": float(look["exposure_fixed"])}
    return {"method": "histogram", "bias": float(look["exposure_bias"]), "min_ev": float(look["exposure_min_ev"]),
            "max_ev": float(look["exposure_max_ev"])}
