"""Seat the rigid Ardent study mesh on the triangles drawn by furrow_study."""

from math import atan, cos, degrees, hypot, sin
from typing import NamedTuple


def on_mesh(z, east, north):
    # Two-metre grid from (191,640), triangles meet along SW to NE.
    i = 191 + 2 * ((east - 191) // 2)
    j = 640 + 2 * ((north - 640) // 2)
    u, v = (east - i) / 2, (north - j) / 2
    far = z(i + 2, j) if u > v else z(i, j + 2)
    return (1 - max(u, v)) * z(i, j) + min(u, v) * z(i + 2, j + 2) + abs(u - v) * far


class Support(NamedTuple):
    height: float
    east_slope: float
    north_slope: float
    low: float
    high: float

    def rotation(self, heading):
        # UE local +Y is south at yaw zero. Positive roll lowers that side.
        forward = self.east_slope * cos(heading) + self.north_slope * sin(heading)
        left = self.north_slope * cos(heading) - self.east_slope * sin(heading)
        return -degrees(heading), degrees(atan(forward)), degrees(atan(left / hypot(1, forward)))


def fit(ground, x, y, heading):
    """Least squares through seven stations on each belt, heights in metres."""
    c, s = cos(heading), sin(heading)
    centre = (2.79 - 2.98) / 2
    points = []
    for v in (-1.49, 1.49):
        for k in range(-3, 4):
            u = k * (2.79 + 2.98) / 6
            h = ground(x + (u + centre) * c - v * s, y + (u + centre) * s + v * c)
            points.append((u, v, h))
    mid = sum(h for u, v, h in points) / len(points)
    a = sum(u * (h - mid) for u, v, h in points) / sum(u * u for u, v, h in points)
    b = sum(v * (h - mid) for u, v, h in points) / sum(v * v for u, v, h in points)
    errors = [h - mid - a * u - b * v for u, v, h in points]
    return Support(mid - a * centre, a * c - b * s, b * c + a * s, min(errors), max(errors))
