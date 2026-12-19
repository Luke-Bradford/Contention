"""Presentation trace. Tick zero is the cook-off at film frame 30."""

from math import asin, atan2, degrees, isfinite

RATE = 240


class Landing:
    def __init__(self, file):
        self.rows = []
        self.impacts = []
        for tick, line in enumerate(file.read_text().splitlines()):
            row = list(map(float, line.split()))
            if len(row) != 20 or not all(map(isfinite, row)) or row[0] != tick or row[13] < 0:
                raise ValueError("Invalid turret trace")
            self.rows.append(row)
            if row[13] > 45:
                if self.impacts and tick - self.impacts[-1][0] < 16:
                    if self.impacts[-1][1] < row[13]:
                        self.impacts[-1] = (tick, *row[13:])
                else:
                    self.impacts.append((tick, *row[13:]))
        if len(self.rows) != 1201 or not self.impacts or self.rows[0][13] != 0:
            raise ValueError("Missing flight or impact")
        if any(r[1:13] != self.rows[-1][1:13] for r in self.rows[-49:]):
            raise ValueError("Turret has not come to rest")

    def pose(self, age):
        row = self.rows[round(age * RATE)]
        x, y, z = row[4:7]
        angles = atan2(y, x), asin(max(-1., min(1., z))), atan2(-row[9], row[12])
        return row[1:4], tuple(map(degrees, angles))
