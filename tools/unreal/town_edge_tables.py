"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""

# The scene's one sun (#733, lead ruling). The target's shadow lines put the sun to the east-north-east (yaw 151.8, tools/unreal/town_edge_sun.py), but its
# camera-facing walls and roof planes are lit, which that sun cannot do: the picture does not agree with itself. The scene keeps ONE physically consistent
# sun, with the pitch from the shadow lengths and the yaw chosen to light the faces the target shows lit (they face the camera, south-south-east, so the
# light travels north-west-ward: yaw -125). Known departure from the target: its shadows fall towards the west-south-west (azimuth 242 degrees), ours towards
# the north-north-west (azimuth 325), 83 degrees apart.
SUN = {"yaw": -125.0, "pitch": -27.0, "lux": 80000.0, "measured_yaw": 151.8}

GROUND_MATERIALS = frozenset({"cobble", "paint", "yard_concrete", "garden", "field", "tree_belt", "garden_roofs"})
AVENUE_MATERIALS = frozenset({"asphalt", "tram", "walk"})

# Leaf palettes for tree groups (sRGB), by tone: the keys are the tones a plan's canopy group may name.
PALETTES = {"scrub": [(120, 98, 52), (150, 120, 56), (100, 92, 54), (172, 138, 60)], "mixed": [(176, 134, 48), (96, 104, 56), (150, 70, 40), (196, 160, 52), (70, 86, 48)],
            "ochre": [(176, 134, 48), (196, 160, 52), (150, 100, 40)], "far": [(96, 96, 70)]}
