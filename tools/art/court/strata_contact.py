"""Check terrain fits and resting clod vertices against the private Vale surface."""

from hashlib import sha256
import json
from math import cos, floor, pi, sin
from pathlib import Path
import sys

import numpy as np

from eject_mesh import mesh
from strata import profile, triangle
from strata_fixture import samples, survey


def rings(height, x, y):
    def ring(count):
        t = np.arange(count) * 2*pi/count
        rows = np.stack([np.ones(count), .5*count*np.cos(t), .5*count*np.sin(t)], axis=-1)
        return rows, np.array([height(a+x, b+y) for _, a, b in rows])

    inner, h = ring(8)
    plane = np.linalg.lstsq(inner, h, rcond=None)[0]
    outer, w = ring(16)
    return np.max(abs(inner@plane-h)), np.max(abs(outer@plane-w))


def corners(bake, cue):
    expected = json.loads(Path(__file__).with_name("eject_release.json").read_bytes())["bake"]
    path = bake / (cue + ".json")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected[path.name]:
        raise ValueError("Wrong trajectory bake")
    vertices = np.array(mesh(json.loads(raw), cue == "verge")[0]).reshape(160, 11, 3)
    if np.any(vertices[:, :5, 2] != 0) or np.any(vertices[:, 5:, 2] <= 0):
        raise ValueError("Unexpected chip base")
    return vertices[:, :5, :2].reshape(-1, 2)


def check(organic, bake):
    z = survey(organic)

    def grade(x, y):
        i, j = floor(x), floor(y)
        return triangle(z(i, j), z(i+1, j), z(i, j+1), z(i+1, j+1), x-i, y-j)

    for p, cue in zip(samples(z), ("verge", "verge", "verge", "road"), strict=True):
        fit = rings(grade, p.x, p.y)
        pts = corners(bake, cue)
        errors = []
        for t in np.arange(32)*pi/16:
            site = profile(z, p.x, p.y, t, p.slot)
            for a, b in pts:
                target = grade(p.x+a*cos(t)+b*sin(t), p.y+b*cos(t)-a*sin(t))
                errors.append(abs(site.z+site.sample(a, -b)-target))
        if not max(errors) <= p.span/510.+1e-9:
            raise ValueError("Resting vertex outside quantisation error")
        print(cue, p.x, p.y, "fit m", np.round(fit, 4), len(errors), "max mm", round(1000*max(errors), 3))


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
