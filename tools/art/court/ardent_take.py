"""The private contact trace for the tank study, shared by the camera and sound."""

import math


def batches(plates, stations):
    paths, slots = tuple(plates), tuple(stations)
    if (len(slots) != 14 or not paths or len(set(paths)) != len(paths)
            or any(type(i) is not int or not 0 <= i < len(paths) for i in slots)):
        raise ValueError("Expected distinct sheets and fourteen valid station indices")
    return paths, slots


def rigid(pose):
    # The order of the three axes also controls which side the rubber faces.
    x, y, z = pose[3:6], pose[6:9], pose[9:12]
    cross = [x[j-2]*y[j-1] - x[j-1]*y[j-2] for j in range(3)]
    return (max(abs(sum(t*t for t in a)-1.) for a in (x, y, z)) < 1.e-6
            and max(abs(u-v) for u, v in zip(cross, z)) < 1.e-6)


class Take:
    def __init__(self, folder):
        self.folder = folder
        rows = [list(map(float, line.split())) for line in (folder/"flight.txt").read_text().splitlines()]
        if (len(rows) != 635 or len(rows[0]) != 4 or any(len(row) != 18 for row in rows[1:15])
                or any(len(row) != 40 for row in rows[15:])
                or any(not math.isfinite(t) for row in rows for t in row)):
            raise ValueError("Expected the complete plate trace")
        self.index = int(rows[0][0])
        self.hull_point = rows[0][1:]
        self.seats = rows[1:15]
        self.path = rows[15:]
        if self.index != rows[0][0] or not 0 <= self.index < 14 or self.index % 7 in (0, 6):
            raise ValueError("Bad panel index")
        if not (all(rigid(v) for v in self.seats)
                and all(rigid(v) and rigid(v[16:28]) and rigid(v[28:40]) for v in self.path)):
            raise ValueError("Invalid plate axes")
        if any(v[13] != (2 if i == self.index else 0) for i, v in enumerate(self.seats)):
            raise ValueError("Unexpected second hit")
        if max(abs(x-y) for x, y in zip(self.path[0][:12], self.seats[self.index][:12])) > .001:
            raise ValueError("Panel teleported on release")
        if any(row != self.path[-1] for row in self.path[-25:]):
            raise ValueError("Plate never settled")
        # One sound and ground cue per strong contact, coalesce rocking.
        self.impacts = []
        for tick, row in enumerate(self.path):
            if row[12] > 75 and (not self.impacts or tick - self.impacts[-1][0] >= 12):
                self.impacts.append((tick, *row[12:16]))
        if not self.impacts:
            raise ValueError("Missing ground contact")

    def plates(self, frame):
        age = frame - 25
        path = self.path[max(0, min(4 * age, len(self.path)-1))]
        for i, seat in enumerate(self.seats):
            values = seat[12:].copy()
            pose = seat[:12]
            if i == self.index:
                if age < 0:
                    values[1:4] = [0., 0., 0.]
                else:
                    pose = path[:12]
            else:
                if i in (self.index-1, self.index+1):
                    pose = path[16:28] if i < self.index else path[28:40]
                # Soot reaches adjacent plates before it reaches the ends.
                delay = .33 * abs(i % 7 - self.index % 7)
                values[4] = min(.89, max(0., (frame-30)/30. - delay) * .205)
            yield pose, values
