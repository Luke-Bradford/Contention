"""Presentation trace. Tick zero is the cook-off at film frame 30."""

from math import asin, atan2, degrees, isfinite

RATE = 240


def valid_pose(row):
    a, b, c, d, e, f, g, h, i = row[4:13]
    return (abs(a*a+b*b+c*c-1.) < 1e-6 and abs(d*d+e*e+f*f-1.) < 1e-6
            and abs(a*d+b*e+c*f) < 1e-6
            and max(abs(b*f-c*e-g), abs(c*d-a*f-h), abs(a*e-b*d-i)) < 1e-6)


class Landing:
    def __init__(self, file):
        self.rows = []
        self.impacts = []
        for tick, line in enumerate(file.read_text().splitlines()):
            row = list(map(float, line.split()))
            if len(row) != 20 or not all(map(isfinite, row)) or row[0] != tick or row[13] < 0:
                raise ValueError("Invalid turret trace")
            if (not valid_pose(row) or tick > 5*RATE or max(map(abs, row[1:4])) > 10000
                    or max(map(abs, row[13:])) > 20000):
                raise ValueError("Invalid turret transform or contact")
            self.rows.append(row)
            if row[13] > 45:
                if self.impacts and tick - self.impacts[-1][0] < 16:
                    if self.impacts[-1][1] < row[13]:
                        self.impacts[-1] = (tick, *row[13:])
                else:
                    self.impacts.append((tick, *row[13:]))
        if len(self.rows) != 5*RATE+1 or not self.impacts or self.rows[0][13] != 0:
            raise ValueError("Missing flight or impact")
        if any(r[1:13] != self.rows[-1][1:13] for r in self.rows[-49:]):
            raise ValueError("Turret has not come to rest")

    def pose(self, age):
        if not 0. <= age <= 5.:
            raise ValueError("Outside turret recording")
        row = self.rows[round(age * RATE)]
        x, y, z = row[4:7]
        angles = atan2(y, x), asin(max(-1., min(1., z))), atan2(-row[9], row[12])
        return row[1:4], tuple(map(degrees, angles))
