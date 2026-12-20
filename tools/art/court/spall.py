"""Pitched roof presentation for two run-20 plans. Local metres east, north, up from footprint SW."""

# SW x, y, width, depth, height to the soffit. The ridge cap stands
# 18.8 cm above the ridge underside on both gable types.
GABLES = {
    "village_house_1": ((8, 0, 12, 8, 6), (0, 0, 8, 6, 3)),
    "farmhouse": ((0, 6, 16, 8, 6), (0, 0, 8, 6, 3.5)),
}
RISE = 2.812
SLOTS = ("ClayTile", "TimberBoard")


def origin(name):
    parts = GABLES[name]
    area = sum(w * h for x, y, w, h, z in parts)
    east = sum(w * h * (x + w / 2) for x, y, w, h, z in parts)
    north = sum(w * h * (y + h / 2) for x, y, w, h, z in parts)
    return east / area, north / area


def cells(name):
    footprint = {
        (i, j)
        for x, y, w, h, z in GABLES[name]
        for i in range(x // 2, (x + w) // 2)
        for j in range(y // 2, (y + h) // 2)
    }
    # Seven rows of 20 bits. The eighth float is a seed, never a row.
    if any(not (0 <= x < 10 and 0 <= y < 7) for x, y in footprint):
        raise ValueError("Footprint exceeds the 10 by 7 roof mask")
    return footprint


def pack(name, pieces, seed, *, gone=False):
    """Whole visible roof read, or empty on clear. (column, row, side in metres) from RoofMarkerM."""
    rows = [0] * 8
    footprint = cells(name)
    if not gone:
        for x, y, side in pieces:
            if side == 0:
                continue
            # RoofMarkerM returns exactly 1.f or 2.f on a visible cell.
            if type(x) is not int or type(y) is not int or (x, y) not in footprint:
                raise ValueError("Expected integer coordinates on the roof")
            if side not in (1, 2) or rows[y] & (3 << (2 * x)):
                raise ValueError("Expected one current mark per covered cell")
            rows[y] |= int(side) << (2 * x)
    if any(rows):
        rows[7] = seed & 1023
    return rows


def plane(name, i, j):
    """Only for reconstructing the pitched box control."""
    e, n = 2 * i + 1, 2 * j + 1
    for x, y, w, h, z in GABLES[name]:
        if x <= e < x + w and y <= n < y + h:
            d = n - y
            # BuildingParts uses the specified 3 m rise, including a
            # level slope on the short wing's ridge.
            direction = 0 if d == h / 2 else (1 if d < h / 2 else -1)
            return z + min(d, h - d) * 6 / h, direction * 6 / h
    raise ValueError("Off roof")
