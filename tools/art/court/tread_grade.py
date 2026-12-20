"""Seat the rigid Ardent study mesh on the triangles drawn by furrow_study."""

from math import atan, cos, degrees, hypot, isfinite, sin
from typing import NamedTuple


def route_from(text):
    """Accept only this contiguous, bounded trace. The study is fully observed."""
    route = []
    for step, row in enumerate(text.splitlines(), 100):
        tick, x, y, heading, pages = map(float, row.split())
        if not (
            tick == step
            and 340 < x < 396
            and 756 < y < 812
            and isfinite(heading)
            and abs(heading) <= 3.142
            and 0 <= pages <= 24
            and pages.is_integer()
        ):
            raise ValueError("Invalid trace")
        route.append((x, y, heading))
    if len(route) != 501 or not pages:
        raise ValueError("Incomplete trace")
    return route


def on_mesh(z, east, north):
    # Two-metre grid from (191,640), triangles meet along SW to NE.
    i = 191 + 2 * ((east - 191) // 2)
    j = 640 + 2 * ((north - 640) // 2)
    u, v = (east - i) / 2, (north - j) / 2
    far = z(i + 2, j) if u > v else z(i, j + 2)
    return (1 - max(u, v)) * z(i, j) + min(u, v) * z(i + 2, j + 2) + abs(u - v) * far


def pressure(rgba, x, y):
    """Coverage over the root and its four neighbours. Same SW window as the study material."""
    i, j = int((x - 336) * 16), int((y - 752) * 16)
    if not (2 <= i < 1022 and 2 <= j < 1022):
        return 0.0
    idx = i + 1024 * j
    offsets = (0, 0, 0, -2, 2, -2048, 2048)
    force = sum(255 - rgba[4 * (idx + d)] for d in offsets) / (255 * len(offsets))
    return min(1.0, force * 1.48)


def scrub_contact(x, y, route):
    """Branches can strike the belly or skirts between and outside the prints."""
    best = 0.0
    direction = 0.0
    for px, py, heading in route:
        dx, dy = x - px, y - py
        if abs(dx) > 5 or abs(dy) > 5:
            continue
        c, s = cos(heading), sin(heading)
        u, v = dx * c + dy * s, dy * c - dx * s
        clearance = hypot(max(0.0, abs(u) - 3.32), max(0.0, abs(v) - 1.92))
        amount = max(0.0, 1.0 - clearance / 0.72)
        if amount > best:
            best, direction = amount, heading
    return best, direction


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
