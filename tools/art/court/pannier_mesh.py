"""Blender batch. Replacement Ardent basket and removable, shot-tested load."""

from math import copysign, cos, exp, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ardent_panel import rack
from brew_fittings import IRON, RIM, WEB, Metal, mul


SAND = (0.363, 0.289, 0.188)
KHAKI = (0.186, 0.170, 0.102)
FELT = (0.082, 0.098, 0.062)
BIND = (0.046, 0.037, 0.023)


def curve(t):
    return copysign(abs(t) ** 0.68, t)


def parcel(m, centre, diameters, colour, ties, phase):
    """Rounded cross sections along Y. Strap compression and edge gathers share the surface."""
    x, y, z = centre
    w, length, h = diameters
    band = 0.030 / length
    stations = sorted({i / 26 for i in range(27)} | {u + d * band for u in ties for d in (-1, 1)})

    def section(t, a):
        u = t - 0.5
        d = min(abs(t - s) for s in ties)
        r = 0.65 + 0.35 * (sin(t * pi) ** 0.26)
        r -= 0.102 * exp(-((d / (band * 1.44)) ** 2))
        fold = 4 * a + t * 8 + phase + 0.77 * sin(17 * t)
        r += 0.048 * sin(fold) + 0.035 * cos(fold * 2 + 1.7 * t) + 0.026 * sin(47 * t + 3 * a)
        height = z + h * (0.5 * curve(sin(a)) * r + 0.056 * cos(6 * t + phase) + 0.134 * u)
        if x > -2:
            # Flatten the bottom fold against the roof. A very slight crown keeps
            # the flattened cap triangles away from the steel and one another.
            height = max(height, 0.723 + 0.003 * (1 + sin(a)) + 0.002 * u * u)
        return (x + w * (0.5 * curve(cos(a)) * r + 0.053 * u),
                y + length * u,
                height)

    n = 22
    angles = [tau * j / n for j in range(n)]
    for i, t in enumerate(stations):
        ring = [section(t, a) for a in angles]
        if i == 0:
            m.face(ring, mul(colour, 0.48))
        else:
            mid = (t + stations[i - 1]) / 2
            bound = any(abs(mid - s) < band for s in ties)
            for j, a in enumerate(angles):
                wear = 0.72 + 0.28 * sin(a) + 0.074 * sin(37 * mid + a * 3.0)
                tint = BIND if bound else colour
                if not bound and j == 8:
                    tint = mul(colour, 0.67)
                m.face([prev[j-1], ring[j-1], ring[j], prev[j]], mul(tint, wear))
        prev = ring
    m.face(ring[::-1], mul(colour, 0.61))
    for t in ties:
        p = section(t, 0.5 * pi)
        m.box(p, (0.096, 0.084, 0.025), RIM, edge=0.007)
        m.box((p[0], p[1], p[2] + 0.013), (0.052, 0.059, 0.013), BIND)
    for t in (0.0, 1.0):
        rim = [section(t, a) for a in angles]
        m.pipe(rim + [rim[0]], 0.009, mul(colour, 0.64))


def load():
    m = Metal()
    # Roof 720 mm above the ring. Stop short of both spring bases and the crew lids.
    parcel(m, (-1.606, 0.173, 0.94), (0.58, 1.12, 0.482), SAND, (0.19, 0.76), 0.42)
    parcel(m, (-1.629, -0.669, 0.913), (0.524, 0.46, 0.396), FELT, (0.52,), 1.79)
    # A smaller folded groundsheet hangs outside the rear rail in two long slings.
    parcel(m, (-2.165, -0.104, 0.713), (0.248, 1.546, 0.445), KHAKI, (0.15, 0.85), 2.7)
    for y in (-0.645, 0.437):
        for x, z, a, b in ((-1.949, 0.923, -2.172, 0.942),
                           (-2.172, 0.942, -2.284, 0.869),
                           (-2.284, 0.869, -2.283, 0.581),
                           (-2.283, 0.581, -2.15, 0.510),
                           (-2.15, 0.510, -2.062, 0.586),
                           (-2.062, 0.586, -1.949, 0.923)):
            m.tube((x, y, z), (a, y, b), 0.025, BIND, 6)
        m.box((-2.042, y, 0.94), (0.082, 0.086, 0.025), IRON)
        m.box((-2.045, y, 0.955), (0.043, 0.043, 0.015), RIM)
    return m


def cage():
    m = rack(rolls=False)
    # Return the webbing onto the two existing transverse rails.
    for y in (-0.66, -0.174, 0.464):
        for x in (-1.249, -1.948):
            m.tube((x, y - 0.046, 0.914), (x, y + 0.046, 0.914), 0.034, WEB)
    return m


def export(folder):
    from ardent_export import raw, write_part
    from court_fbx import save_json
    from hashlib import sha256

    folder.mkdir()
    cargo = load()
    rows = [write_part(folder, "SM_Pannier_" + kind, mesh, plate=True)
            for kind, mesh in (("Cage", cage()), ("Load", cargo))]
    data = raw(cargo)
    (folder / "load.raw").write_bytes(data)
    save_json(folder / "pannier.json", dict(meshes=rows, surface=sha256(data).hexdigest()))


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
