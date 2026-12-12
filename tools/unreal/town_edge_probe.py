"""The probe sphere of the TownEdge light meter (#754): which console lines show it, and what its shading says.

    python town_edge_probe.py schedule            the CameraMatch lines of the two probe views (run_town_edge_probe.ps1 reads them)
    python town_edge_probe.py measure <dir> [--out probe.txt]
                                                  reads <dir>/{sun,away}_{pre,base,normal}.exr: irradiance by the direction of the surface normal

Contention.LightCards puts one 2 m matte sphere (base colour 0.5) 10.5 m beside the first place's row. A point of it with world normal n shows the light that
arrives from the hemisphere around n, so reading the scene-linear colour against the normal gives (1) the direction the sky's light comes from (an HDRI turned
to the sun: its bright side must face the sun's azimuth) and (2) the ground bounce: a normal pointing down is lit by the ground alone, one pointing up by the sky
and sun. Two views, one from each side, so every azimuth of the normal ring is seen once. Plain Python (numpy)."""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_tables as T  # noqa: E402

DISTANCE_M, HEIGHT_M, PITCH, HFOV = 8.0, 3.5, -12.0, 40.0
BASE = 0.5


def sphere_sim(place):
    """Sim (x, y) of the probe sphere for a card place: 10.5 m along Across = (-Hy, Hx) in engine axes, as ContentionLightRig.cpp places it."""
    yaw = math.radians(T.SUN["yaw"])
    hx, hy = math.cos(yaw), math.sin(yaw)
    ex, ey = place[0] * 100.0 - hy * 1050.0, -place[1] * 100.0 + hx * 1050.0
    return ex / 100.0, -ey / 100.0


def schedule_lines():
    sx, sy = sphere_sim(T.CARD_PLACES[0])
    out = []
    for view, yaw in (("sun", T.SUN["yaw"]), ("away", T.SUN["yaw"] + 180.0)):
        psi = math.radians(yaw)
        out.append((view, f"Contention.CameraMatch {sx - DISTANCE_M * math.cos(psi):.3f} {sy + DISTANCE_M * math.sin(psi):.3f} {HEIGHT_M:g} {PITCH:g} {yaw:g} {HFOV:g}"))
    return out


def probe_points(pre, base, normal):
    """(azimuth deg, elevation deg, R, G, B) of every well-inside pixel of the probe sphere (base colour 0.5), azimuth = engine yaw of the normal."""
    m = (np.abs(base["R"] - BASE) < 0.012) & (np.abs(base["G"] - BASE) < 0.012) & (np.abs(base["B"] - BASE) < 0.012)
    for _ in range(3):
        k = m.copy()
        k[1:, :] &= m[:-1, :]
        k[:-1, :] &= m[1:, :]
        k[:, 1:] &= m[:, :-1]
        k[:, :-1] &= m[:, 1:]
        m = k
    bh, bw = base["R"].shape
    lh, lw = pre["R"].shape
    ys, xs = np.nonzero(m)
    n = np.stack([2.0 * normal[c][ys, xs] - 1.0 for c in "RGB"], -1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    ly, lx = np.minimum(ys * lh // bh, lh - 1), np.minimum(xs * lw // bw, lw - 1)
    rgb = np.stack([pre[c][ly, lx] for c in "RGB"], -1)
    az = np.degrees(np.arctan2(n[:, 1], n[:, 0])) % 360.0
    el = np.degrees(np.arcsin(np.clip(n[:, 2], -1, 1)))
    return az, el, rgb


def report(folder, label=""):
    from exr_read import read_exr
    az, el, rgb = [], [], []
    for view in ("sun", "away"):
        d = {k: read_exr(os.path.join(folder, f"{view}_{k}.exr")) for k in ("pre", "base", "normal")}
        a, e, c = probe_points(d["pre"], d["base"], d["normal"])
        az.append(a)
        el.append(e)
        rgb.append(c)
    az, el, rgb = np.concatenate(az), np.concatenate(el), np.concatenate(rgb)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722])
    lines = [f"probe sphere (base colour 0.5), scene-linear, by the direction of the surface normal {label}".rstrip(),
             f"pixels {len(lum)}; sun azimuth {(T.SUN['yaw'] + 180.0) % 360:.1f} deg, elevation {-T.SUN['pitch']:.1f} deg (the direction TO the sun)",
             "horizontal normals (|elevation| < 15 deg), by azimuth of 30 deg:   az  n   R       G       B      lum"]
    ring = np.abs(el) < 15
    for a0 in range(0, 360, 30):
        s = ring & (((az - a0) % 360.0) < 30)
        if s.sum() >= 20:
            c = np.median(rgb[s], axis=0)
            lines.append(f"                                                       {a0:3d} {s.sum():5d}  {c[0]:.5f} {c[1]:.5f} {c[2]:.5f} {float(c @ np.array([0.2126, 0.7152, 0.0722])):.5f}")
    lines.append("by elevation of the normal (all azimuths seen):   el band     n      lum")
    for e0 in range(-60, 90, 30):
        s = (el >= e0) & (el < e0 + 30)
        if s.sum() >= 20:
            lines.append(f"                                          {e0:+4d}..{e0 + 30:+4d} {s.sum():6d}  {float(np.median(lum[s])):.5f}")
    return lines


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("schedule", "measure"))
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    if a.what == "schedule":
        for name, cmd in schedule_lines():
            print(name + "|" + cmd)
    else:
        text = report(a.folder, a.label)
        print("\n".join(text))
        if a.out:
            open(a.out, "w", encoding="utf-8").write("\n".join(text) + "\n")
