"""Which blockout boxes of the look-dev street are stand-ins for imported assets (#462, #548). Plain Python, no
Unreal: setup_street_map.py builds its BOXES and STAND_INS from this, and test_street_standins.py checks it against
the art lane's props file.

A stand-in is a blockout box tagged "StandIn" + the id of each asset that replaces it; import_street_assets.py removes
every actor with the tags "StandIn" and the id of an asset it places. The yard wall's two slabs are stand-ins for the
four 22 m wall runs: the south slab for yard_wall_a and yard_wall_b, the north one for yard_wall_c and yard_wall_d. A slab
carries both ids of its runs, so the first of them to be placed removes it (the other has nothing left to remove). A
manifest that carries only one of the two runs of a slab still loses the whole slab.
"""

WALL_X = -8.2  # the line of the yard wall along the west pavement (sim metres)
WALL_THICKNESS = 0.18
WALL_HEIGHT = 2.3
# (y0, y1, ids): the slab of each stretch of wall, between its gap's edges, and the assets that stand in it.
WALL_SLABS = (
    (-10.0, 34.0, ("yard_wall_a", "yard_wall_b")),
    (40.0, 84.0, ("yard_wall_c", "yard_wall_d")),
)
# The stand-in boxes at the end of BOXES, in order: (surface, asset ids). The roof goes with the house.
LAYOUT = (
    ("wall", WALL_SLABS[0][2]),
    ("wall", WALL_SLABS[1][2]),
    ("panel", ("panel_block_a",)),
    ("panel", ("panel_block_b",)),
    ("plaster", ("corner_house",)),
    ("roof", ("corner_house",)),
)


def wall_boxes():
    """The yard wall's BOXES entries (surface, cx, cy, sx, sy, height, base), sim metres."""
    return [("wall", WALL_X, (y0 + y1) / 2, WALL_THICKNESS, y1 - y0, WALL_HEIGHT, 0.0) for y0, y1, _ids in WALL_SLABS]


def stand_in_ids(surfaces):
    """{index into surfaces: asset ids} for the stand-ins, which are the last len(LAYOUT) boxes. `surfaces` is each
    box's surface in BOXES order. Raises ValueError when the tail is not the layout's (a box added or moved)."""
    start = len(surfaces) - len(LAYOUT)
    if start < 0 or tuple(surfaces[start:]) != tuple(surface for surface, _ids in LAYOUT):
        raise ValueError(f"the last {len(LAYOUT)} boxes must be {[surface for surface, _ids in LAYOUT]}, "
                         f"got {list(surfaces[max(start, 0):])}")
    return {start + n: ids for n, (_surface, ids) in enumerate(LAYOUT)}
