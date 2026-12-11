"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""

GROUND_MATERIALS = frozenset({"cobble", "paint", "yard_concrete", "garden", "field", "tree_belt", "garden_roofs"})
AVENUE_MATERIALS = frozenset({"asphalt", "tram", "walk"})

# Leaf palettes for tree groups (sRGB), by tone: the keys are the tones a plan's canopy group may name.
PALETTES = {"scrub": [(120, 98, 52), (150, 120, 56), (100, 92, 54), (172, 138, 60)], "mixed": [(176, 134, 48), (96, 104, 56), (150, 70, 40), (196, 160, 52), (70, 86, 48)],
            "ochre": [(176, 134, 48), (196, 160, 52), (150, 100, 40)], "far": [(96, 96, 70)]}
