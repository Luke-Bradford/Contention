"""Clods and crushed stems from a measured side sheet contact, distances in metres."""

from math import atan2, cos, hypot, sin, tau
from random import Random

from brew_fittings import Metal, mul


def scuff(ground, x, y, vx, vy, impulse, seed):
    """Bound the size of each disturbance. A later hit keeps earlier marks."""
    speed = min(6., hypot(vx, vy))
    az = atan2(vy, vx)
    c, s = cos(az), sin(az)
    force = min(1., max(.1, impulse / 300.))
    run = .075 + (.047 + .045*force)*speed
    width = .075 + .094*force
    mesh = Metal()
    rng = Random(seed)
    r = rng.uniform

    def at(u, v, lift):
        a, b = x + u*c - v*s, y + u*s + v*c
        return a, b, ground.height(a, b) + lift

    # Dark earth in the skid, broken lips and lighter straw swept forward.
    for j in range(36):
        side = rng.choice((-1., 1.))
        edge = j % 3 == 0
        u = run * r(-.22, 1.24 if edge else .88)
        v = side * width * (r(.74, 1.45) if edge else r(0., .72))
        length = r(.046, .12)*(.64 + .52*force)
        height = r(.018, .068) * force if edge else r(.008, .024)
        soil = (.088, .057, .027) if not edge else (.164, .1, .044)
        tip = at(u, v, height)
        ring = []
        for k in range(5):
            a = k*tau/5.
            ring.append(at(u+length*cos(a), v+r(.39, .81)*length*sin(a), -.009))
        for k in range(5):
            mesh.face([tip, ring[k-1], ring[k]], mul(soil, r(.49, 1.16)))
        if edge:
            straw = at(u, v, .004)
            mesh.face([straw, at(u+.08, v-.022, .033), at(u+.23, v+.03*side, .017)],
                      mul((.22, .185, .071), r(.56, 1.12)))
    return mesh


def contacts(ground, take):
    for tick, impulse, x, y, _ in take.impacts:
        if not 0 < tick < len(take.path):
            raise ValueError("Expected a contact after release and inside the trace")
        p, q = take.path[tick-1], take.path[tick]
        # The capture stores the sheet pivot in cm, sampled every 1/120 s.
        vx, vy = (q[0]-p[0])*1.2, (q[1]-p[1])*1.2
        yield tick, scuff(ground, x*.01, y*.01, vx, vy, impulse, tick)


def clearances(ground, vertices, path):
    """Closest rendered vertex to the strip at each tick, in millimetres."""
    points = set(vertices)
    for row in path:
        pose = row[:12]

        def gap(p):
            u, v, w = p
            x, y, z = (.01*pos + u*a + v*b + w*c for pos, a, b, c in
                       zip(pose[:3], pose[3:6], pose[6:9], pose[9:12], strict=True))
            return 1000. * (z - ground.height(x, y))

        yield min(map(gap, points))


if __name__ == "__main__":
    from pathlib import Path
    import sys
    from ardent_take import Take
    from bough_field import Surface
    from marl_field import surface
    from spur_sheet import BANK, sheet

    take = Take(Path(sys.argv[1]))
    gaps = list(clearances(Surface(surface()[0]), sheet(BANK[take.index]).p, take.path))
    print(f"Minimum {min(gaps):.3f} mm at tick {gaps.index(min(gaps))}, rest {gaps[-1]:.3f} mm")
    if min(gaps) < -1. or gaps[-1] > 1.:
        raise ValueError("Check the loose sheet against the study terrain")
