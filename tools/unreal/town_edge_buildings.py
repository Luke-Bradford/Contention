"""Building form for the TownEdge scene (#737, pass 6): the eleven buildings that carry the frame, built from a written spec (docs in the PR: specs.md).

Pure Python (no engine): every builder returns slots {slot name: [polygons]}, polygons being lists of (x, y, z) in sim metres, wound outward. setup_town_edge.py
turns the slots into an OBJ and gives each slot a material (setup_town_edge.house_materials maps each slot to a set or a flat colour from `FLAT` and `ROOF_TONES` below).

A house is built in its own local frame (r along the ridge, c across it, z up) and placed through a `Rect` (the plan's ground quad):
  roof      gable, hip or half-hip ends, eave overhang, a fascia and gutter, rake boards, ridge and hip caps; the covering is geometry: tile courses are
            sawtooth steps (a 3 cm lip each, so every course throws a shadow line), sheet roofs have standing seams; tone runs by batch and repair patches
            (not noise): each run of a course is one tone, 55 % of the runs repeat the tone below, and a few rectangles of courses are repair batches.
  walls     panels with recessed openings; a window is a reveal, a painted frame in the reveal with a transom and a bar, a sill that projects, a lintel;
            plinth band; stains that follow water (a streak below a sill, a band under the eaves with a ragged lower edge, rising damp at the plinth).
  extras    chimneys with cap slab and pot, downpipes, door steps, arched openings (church), shopfronts with fascia and awning.
Look-only rule: nothing here is traced from the target; the specs name proportions read from it.
"""
from __future__ import annotations

import math
import random
import zlib
from collections import defaultdict

# --------------------------------------------------------------------------------------------------------------------
# vector helpers


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def newell(poly):
    n = [0.0, 0.0, 0.0]
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return tuple(n)


def rng_for(key: str) -> random.Random:
    return random.Random(zlib.crc32(key.encode()))


class Rect:
    """An oriented rectangle on the ground from the plan's quad (a, b, c, d): u along ab, w along bc; `p(su, sw, z)` is the point su and sw from the centre."""

    def __init__(self, quad):
        a, b, c = [tuple(p) for p in quad[:3]]
        self.centre = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        ab, bc = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        self.lu, self.lw = math.hypot(*ab), math.hypot(*bc)
        self.u = (ab[0] / self.lu, ab[1] / self.lu)
        self.w = (bc[0] / self.lw, bc[1] / self.lw)

    def p(self, su, sw, z):
        return (self.centre[0] + self.u[0] * su + self.w[0] * sw, self.centre[1] + self.u[1] * su + self.w[1] * sw, z)


# --------------------------------------------------------------------------------------------------------------------
# materials: slot names are mapped to sets and colours by setup_town_edge.house_materials (FLAT, ROOF_TONES and PATCH below)
ROOF_TONES = {      # tone slots of a roof: (colour factor, weight); the last tone is the repair batch (colour given by the spec's `patch` unless None)
    "tile": [(0.9, 0.3), (1.0, 0.36), (1.08, 0.22), (0.8, 0.12)],
    "sheet": [(0.92, 0.3), (1.0, 0.32), (1.08, 0.24), (0.82, 0.14)],
}
FLAT = {"frame": (214, 208, 196), "sill": (186, 176, 160), "gutter": (58, 54, 52), "soffit": (70, 62, 54), "door": (92, 60, 42), "cap": (150, 144, 132),
        "pot": (46, 42, 40), "glass_a": (58, 62, 70), "glass_b": (122, 134, 148), "glass_c": (84, 92, 104), "rooflight": (170, 178, 184), "awning": (112, 104, 92),
        "pave": (138, 128, 116), "kerb": (150, 142, 130), "louvre": (36, 34, 32), "stone": (176, 160, 138), "metal": (72, 70, 70), "joint": (104, 98, 90), "fascia": (126, 88, 76)}

PATCH = {"tile": (150, 96, 74), "sheet": (136, 84, 62)}      # repair batches: rust-red tile, rusted sheet (the target's roofs carry both)


# --------------------------------------------------------------------------------------------------------------------


class Build:
    """One block (a house, a hall, a bay) in its local frame."""

    def __init__(self, rect: Rect, slots, rng, spec, uid):
        self.rect, self.slots, self.rng, self.spec, self.uid = rect, slots, rng, spec, uid
        along = spec.get("along", "long")
        self.along_u = {"long": rect.lu >= rect.lw, "short": rect.lu < rect.lw, "u": True, "w": False}[along]
        self.hr = (rect.lu if self.along_u else rect.lw) / 2
        self.hc = (rect.lw if self.along_u else rect.lu) / 2
        self.eave = spec["eave"]
        self.ridge = spec["ridge"]
        self.kind = spec.get("roof_kind", "tile")

    # -- placement and orientation
    def W(self, r, c, z):
        return self.rect.p(r, c, z) if self.along_u else self.rect.p(c, r, z)

    def V(self, o):
        a = self.W(0, 0, 0)
        b = self.W(o[0], o[1], o[2])
        return (b[0] - a[0], b[1] - a[1], b[2] - a[2])

    def emit(self, slot, pts, out=None, inside=None):
        """Add a polygon given in local (r, c, z), wound so its normal points along the local vector `out` (or away from the local point `inside`)."""
        poly = [self.W(*p) for p in pts]
        n = newell(poly)
        if out is not None:
            want = self.V(out)
        else:
            cen = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
            want = sub(self.V(sub(cen, inside)), (0, 0, 0)) if inside is not None else n
        if dot(n, want) < 0:
            poly.reverse()
        self.slots[slot].append(poly)

    def box(self, slot, r0, r1, c0, c1, z0, z1, bottom=False):
        cen = ((r0 + r1) / 2, (c0 + c1) / 2, (z0 + z1) / 2)
        for pts in ([(r0, c0, z1), (r1, c0, z1), (r1, c1, z1), (r0, c1, z1)],
                    [(r0, c0, z0), (r1, c0, z0), (r1, c0, z1), (r0, c0, z1)], [(r0, c1, z0), (r1, c1, z0), (r1, c1, z1), (r0, c1, z1)],
                    [(r0, c0, z0), (r0, c1, z0), (r0, c1, z1), (r0, c0, z1)], [(r1, c0, z0), (r1, c1, z0), (r1, c1, z1), (r1, c0, z1)]):
            self.emit(slot, pts, inside=cen)
        if bottom:
            self.emit(slot, [(r0, c0, z0), (r1, c0, z0), (r1, c1, z0), (r0, c1, z0)], out=(0, 0, -1))

    def beam(self, slot, a, b, w, h):
        """A square-section beam along the local segment a -> b (w across horizontally, h tall), e.g. a ridge cap, a gutter, a hip cap."""
        d = unit(sub(b, a))
        lat = unit(cross(d, (0, 0, 1))) if abs(d[2]) < 0.99 else (1, 0, 0)
        up = unit(cross(lat, d))
        c = []
        for pt in (a, b):
            for sw, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                c.append(add(pt, add(mul(lat, sw * w / 2), mul(up, sh * h / 2))))
        mid = lerp(a, b, 0.5)
        for i in range(4):
            j = (i + 1) % 4
            self.emit(slot, [c[i], c[j], c[4 + j], c[4 + i]], inside=mid)
        self.emit(slot, [c[0], c[1], c[2], c[3]], inside=mid)
        self.emit(slot, [c[4], c[5], c[6], c[7]], inside=mid)

    # -- sides
    def sides(self):
        hr, hc = self.hr, self.hc
        return {"c+": dict(p0=(-hr, hc), d=(1, 0), n=(0, 1), L=2 * hr), "c-": dict(p0=(hr, -hc), d=(-1, 0), n=(0, -1), L=2 * hr),
                "r+": dict(p0=(hr, hc), d=(0, -1), n=(1, 0), L=2 * hc), "r-": dict(p0=(-hr, -hc), d=(0, 1), n=(-1, 0), L=2 * hc)}

    @staticmethod
    def pt(sd, s, z, depth=0.0):
        return (sd["p0"][0] + sd["d"][0] * s - sd["n"][0] * depth, sd["p0"][1] + sd["d"][1] * s - sd["n"][1] * depth, z)

    def faces_camera(self, sd, cam_dir=(0.0, -1.0)):
        v = self.V((sd["n"][0], sd["n"][1], 0))
        return v[0] * cam_dir[0] + v[1] * cam_dir[1] > 0.25

    def wall_panel(self, sd, z0, z1, ops, wall_slot="wall"):
        """The wall plane of one side with rectangular holes, as outward quads (the holes' own reveals and backs come from `opening`)."""
        n3 = (sd["n"][0], sd["n"][1], 0.0)
        zs = sorted({z0, z1} | {o["z0"] for o in ops} | {o["z1"] for o in ops})
        for za, zb in zip(zs, zs[1:]):
            if zb - za < 1e-4:
                continue
            cover = sorted((o for o in ops if o["z0"] <= za + 1e-6 and o["z1"] >= zb - 1e-6), key=lambda o: o["s0"])
            pos = 0.0
            for o in cover:
                if o["s0"] > pos + 1e-4:
                    self.emit(wall_slot, [self.pt(sd, pos, za), self.pt(sd, o["s0"], za), self.pt(sd, o["s0"], zb), self.pt(sd, pos, zb)], out=n3)
                pos = max(pos, o["s1"])
            if pos < sd["L"] - 1e-4:
                self.emit(wall_slot, [self.pt(sd, pos, za), self.pt(sd, sd["L"], za), self.pt(sd, sd["L"], zb), self.pt(sd, pos, zb)], out=n3)

    def opening(self, sd, o, depth=0.2):
        """Reveal, glass back, frame, bars, sill and lintel of one rectangular opening `o` (dict s0 s1 z0 z1 kind ...)."""
        n3 = (sd["n"][0], sd["n"][1], 0.0)
        s0, s1, z0, z1 = o["s0"], o["s1"], o["z0"], o["z1"]
        p = lambda s, z, d=0.0: self.pt(sd, s, z, d)
        kind = o.get("kind", "win")
        back = "door" if kind == "door" else ("louvre" if kind == "louvre" else o.get("glass", "glass_a"))
        self.emit(back, [p(s0, z0, depth), p(s1, z0, depth), p(s1, z1, depth), p(s0, z1, depth)], out=n3)
        mid = ((s0 + s1) / 2, (z0 + z1) / 2)
        ctr = self.pt(sd, mid[0], mid[1], depth / 2)
        for a, b in (((s0, z0), (s0, z1)), ((s1, z0), (s1, z1)), ((s0, z1), (s1, z1)), ((s0, z0), (s1, z0))):
            self.emit("wall", [p(a[0], a[1]), p(b[0], b[1]), p(b[0], b[1], depth), p(a[0], a[1], depth)], inside=ctr)
        if kind in ("win", "door", "shop"):
            fd, fw = 0.1, o.get("fw", 0.075)                       # the frame sits 10 cm into the reveal
            for a, b in (((s0, z0), (s0 + fw, z1)), ((s1 - fw, z0), (s1, z1)), ((s0, z1 - fw), (s1, z1)), ((s0, z0), (s1, z0 + fw))):
                if kind == "door" and a[1] == z0 and b[1] == z0 + fw:
                    continue
                self.emit("frame", [p(a[0], a[1], fd), p(b[0], a[1], fd), p(b[0], b[1], fd), p(a[0], b[1], fd)], out=n3)
            if kind == "win" and not o.get("arch"):
                sm = (s0 + s1) / 2
                zt = z0 + (z1 - z0) * 0.68
                self.emit("frame", [p(sm - 0.025, z0, fd), p(sm + 0.025, z0, fd), p(sm + 0.025, z1, fd), p(sm - 0.025, z1, fd)], out=n3)
                self.emit("frame", [p(s0, zt - 0.025, fd), p(s1, zt - 0.025, fd), p(s1, zt + 0.025, fd), p(s0, zt + 0.025, fd)], out=n3)
            # sill: projects 12 cm, 8 cm tall, wider than the opening by 8 cm each side; lintel: a pale stone band above
            if o.get("sill", kind == "win"):
                sa, sb = s0 - 0.08, s1 + 0.08
                self.box_side(sd, "sill", sa, sb, z0 - 0.07, z0 + 0.01, 0.13)
            if o.get("lintel", False):
                self.box_side(sd, "sill", s0 - 0.1, s1 + 0.1, z1, z1 + 0.14, 0.05)
        if o.get("arch"):
            self.arch_head(sd, s0, s1, z0, z1, kind)

    def arch_head(self, sd, s0, s1, z0, z1, kind):
        """A round head on a rectangular hole: the opening runs z0..z1 (z1 the crown), the corners above the spring line are closed with wall
        triangles, a stone ring follows the arc and the sides, bars divide the glass; a belfry opening (kind 'louvre') gets louvre slats."""
        n3 = (sd["n"][0], sd["n"][1], 0.0)
        R = (s1 - s0) / 2
        sc = (s0 + s1) / 2
        zs = z1 - R
        arc = lambda th, rad: (sc + rad * math.cos(th), zs + rad * math.sin(th))
        steps = 8
        ths = [math.pi - math.pi / 2 * i / steps for i in range(steps + 1)]
        for sgn, corner in ((0, (s0, z1)), (1, (s1, z1))):
            t_list = ths if sgn == 0 else [math.pi - th for th in ths]
            for a, b in zip(t_list, t_list[1:]):
                pa, pb = arc(a, R), arc(b, R)
                self.emit("wall", [self.pt(sd, corner[0], corner[1]), self.pt(sd, pa[0], pa[1]), self.pt(sd, pb[0], pb[1])], out=n3)
        full = [math.pi * i / (2 * steps) for i in range(2 * steps + 1)]
        ring = 0.17
        for a, b in zip(full, full[1:]):
            pa, pb, qa, qb = arc(a, R), arc(b, R), arc(a, R + ring), arc(b, R + ring)
            self.emit("stone", [self.pt(sd, pa[0], pa[1], -0.04), self.pt(sd, pb[0], pb[1], -0.04), self.pt(sd, qb[0], qb[1], -0.04), self.pt(sd, qa[0], qa[1], -0.04)], out=n3)
        for sgn, x in ((-1, s0), (1, s1)):
            xa, xb = (x - ring, x) if sgn < 0 else (x, x + ring)
            self.emit("stone", [self.pt(sd, xa, z0, -0.04), self.pt(sd, xb, z0, -0.04), self.pt(sd, xb, zs, -0.04), self.pt(sd, xa, zs, -0.04)], out=n3)
        fd = 0.1
        self.emit("frame", [self.pt(sd, sc - 0.03, z0, fd), self.pt(sd, sc + 0.03, z0, fd), self.pt(sd, sc + 0.03, z1 - 0.05, fd), self.pt(sd, sc - 0.03, z1 - 0.05, fd)], out=n3)
        self.emit("frame", [self.pt(sd, s0, zs - 0.03, fd), self.pt(sd, s1, zs - 0.03, fd), self.pt(sd, s1, zs + 0.03, fd), self.pt(sd, s0, zs + 0.03, fd)], out=n3)
        if kind == "louvre":
            z = z0 + 0.2
            while z < zs:
                self.emit("louvre", [self.pt(sd, s0, z, 0.1), self.pt(sd, s1, z, 0.1), self.pt(sd, s1, z + 0.1, 0.1), self.pt(sd, s0, z + 0.1, 0.1)], out=n3)
                z += 0.28

    def box_side(self, sd, slot, s0, s1, z0, z1, proud):
        """A box standing `proud` m off the wall plane between s0..s1 and z0..z1 (a sill, a band, a step)."""
        n3 = (sd["n"][0], sd["n"][1], 0.0)
        p = lambda s, z, d=0.0: self.pt(sd, s, z, -d)
        mid = self.pt(sd, (s0 + s1) / 2, (z0 + z1) / 2, 0.0)
        self.emit(slot, [p(s0, z0, proud), p(s1, z0, proud), p(s1, z1, proud), p(s0, z1, proud)], out=n3)
        self.emit(slot, [p(s0, z1, 0), p(s1, z1, 0), p(s1, z1, proud), p(s0, z1, proud)], out=(0, 0, 1))
        self.emit(slot, [p(s0, z0, 0), p(s0, z1, 0), p(s0, z1, proud), p(s0, z0, proud)], inside=mid)
        self.emit(slot, [p(s1, z0, 0), p(s1, z1, 0), p(s1, z1, proud), p(s1, z0, proud)], inside=mid)

    # -- roof
    def roof_planes(self, ends, ov=0.4, vg=0.22):
        """The roof's planes as (B0, B1, T0, T1, kind): eave edge B0 -> B1 and top edge T0 -> T1 in local coordinates; kind 'side' or 'end'."""
        hr, hc, eave, ridge = self.hr, self.hc, self.eave, self.ridge
        slope = (ridge - eave) / hc
        ze = eave - slope * ov
        em, ep = ends
        rm = hr + (vg if em == "gable" else ov)
        rp = hr + (vg if ep == "gable" else ov)
        half = max(hr - hc * 0.5, hr * 0.3)
        tm = rm if em == "gable" else half
        tp = rp if ep == "gable" else half
        c = hc + ov
        planes = [((-rm, c, ze), (rp, c, ze), (-tm, 0, ridge), (tp, 0, ridge), "side"), ((rp, -c, ze), (-rm, -c, ze), (tp, 0, ridge), (-tm, 0, ridge), "side")]
        if ep == "hip":
            planes.append(((rp, c, ze), (rp, -c, ze), (tp, 0, ridge), (tp, 0, ridge), "end"))
        if em == "hip":
            planes.append(((-rm, -c, ze), (-rm, c, ze), (-tm, 0, ridge), (-tm, 0, ridge), "end"))
        return planes, ze, (rm, rp, c, tm, tp)

    def plane_cover(self, plane, tag, kind, patches=()):
        """The covering of one roof plane as geometry. kind 'tile': sawtooth courses; 'sheet': panels with standing seams. Tone slots roof<k>."""
        B0, B1, T0, T1, _k = plane
        nrm = unit(cross(sub(B1, B0), sub(T0, B0)))
        if dot(nrm, (0, 0, 1)) < 0:
            nrm = mul(nrm, -1)
        down = unit(sub(lerp(B0, B1, 0.5), lerp(T0, T1, 0.5)))
        slope_len = math.dist(lerp(B0, B1, 0.5), lerp(T0, T1, 0.5))
        width = max(math.dist(B0, B1), math.dist(T0, T1))
        tones = ROOF_TONES[kind]
        ntone = len(tones) + 1                    # the last tone is the patch
        weights = [w for _f, w in tones]
        rng = self.rng
        pick = lambda: rng.choices(range(len(tones)), weights)[0]
        if kind == "tile":
            n = max(3, round(slope_len / 0.34))
            cols = max(2, round(width / 1.15))
            grid = []
            for i in range(n):
                row = []
                for j in range(cols):
                    row.append(grid[i - 1][j] if i and rng.random() < 0.62 else pick())
                grid.append(row)
            for (t0, t1, s0, s1) in patches:            # repair batches: rectangles of courses in the patch tone
                for i in range(n):
                    if t0 <= (i + 0.5) / n <= t1:
                        for j in range(cols):
                            if s0 <= (j + 0.5) / cols <= s1:
                                grid[i][j] = ntone - 1
            lip = 0.032
            for i in range(n):
                tm, tp = i / n, (i + 1) / n
                for j in range(cols):
                    sa, sb = j / cols, (j + 1) / cols
                    slot = f"roof{grid[i][j]}"
                    a0 = lerp(lerp(B0, T0, tm), lerp(B1, T1, tm), sa)
                    a1 = lerp(lerp(B0, T0, tm), lerp(B1, T1, tm), sb)
                    b0 = lerp(lerp(B0, T0, tp), lerp(B1, T1, tp), sa)
                    b1 = lerp(lerp(B0, T0, tp), lerp(B1, T1, tp), sb)
                    lift = mul(nrm, lip)
                    self.emit(slot, [add(a0, lift), add(a1, lift), b1, b0], out=nrm)
                    self.emit(slot, [a0, a1, add(a1, lift), add(a0, lift)], out=down)           # the course's butt: the dark line under each course
        else:
            pw = 0.62
            cols = max(2, round(width / pw))
            seam = 0.034
            for j in range(cols):
                sa, sb = j / cols, (j + 1) / cols
                base_slot = f"roof{pick()}"
                a0, a1 = lerp(B0, B1, sa), lerp(B0, B1, sb)
                b0, b1 = lerp(T0, T1, sa), lerp(T0, T1, sb)
                nseg = 5          # a panel is cut along the slope so a repair batch covers only the courses (t0..t1) it names
                for m in range(nseg):
                    slot = base_slot
                    for (t0, t1, s0, s1) in patches:
                        if s0 <= (j + 0.5) / cols <= s1 and t0 <= (m + 0.5) / nseg <= t1:
                            slot = f"roof{ntone - 1}"
                    ma, mb = m / nseg, (m + 1) / nseg
                    self.emit(slot, [lerp(a0, b0, ma), lerp(a1, b1, ma), lerp(a1, b1, mb), lerp(a0, b0, mb)], out=nrm)
                if j:           # the seam: a raised rib on the joint to the previous panel
                    e0, e1 = lerp(B0, B1, sa), lerp(T0, T1, sa)
                    lift = mul(nrm, seam)
                    wv = mul(unit(sub(B1, B0)), 0.02)
                    self.emit(f"roof{ntone - 2}", [add(sub(e0, wv), lift), add(add(e0, wv), lift), add(add(e1, wv), lift), add(sub(e1, wv), lift)], out=nrm)
                    self.emit("ridge", [sub(e0, wv), add(sub(e0, wv), lift), add(sub(e1, wv), lift), sub(e1, wv)], out=mul(unit(sub(B1, B0)), -1))
                    self.emit("ridge", [add(e0, wv), add(add(e0, wv), lift), add(add(e1, wv), lift), add(e1, wv)], out=unit(sub(B1, B0)))

    def roof(self, ends, patches=None, ov=0.4):
        planes, ze, (rm, rp, c, tm, tp) = self.roof_planes(ends, ov)
        patches = patches or {}
        for k, pl in enumerate(planes):
            self.plane_cover(pl, f"{self.uid}{k}", self.kind, patches.get(k, ()))
        ridge = self.ridge
        # ridge cap and hip caps
        self.beam("ridge", (-tm, 0, ridge + 0.05), (tp, 0, ridge + 0.05), 0.3, 0.14)
        self.hip_ends = (ends, rm, rp, tm, tp, ze)
        if ends[1] == "hip":
            for sgn in (-1, 1):
                self.beam("ridge", (tp, 0, ridge + 0.04), (rp, sgn * c, ze + 0.04), 0.22, 0.1)
        if ends[0] == "hip":
            for sgn in (-1, 1):
                self.beam("ridge", (-tm, 0, ridge + 0.04), (-rm, sgn * c, ze + 0.04), 0.22, 0.1)
        # eave fascia and gutter along the long sides; verge boards on the rake of the gable ends
        for sgn in (-1, 1):
            self.beam("gutter", (-rm, sgn * (c + 0.03), ze - 0.06), (rp, sgn * (c + 0.03), ze - 0.06), 0.13, 0.17)
        for end, rr, tt, sg in ((ends[0], -rm, -tm, -1), (ends[1], rp, tp, 1)):
            if end == "hip":
                self.beam("gutter", (rr + sg * 0.03, -c, ze - 0.06), (rr + sg * 0.03, c, ze - 0.06), 0.13, 0.17)
            else:
                for sgn in (-1, 1):
                    self.beam("gutter", (rr, sgn * c, ze), (rr, 0, ridge), 0.07, 0.15)       # the verge board
        # soffit: the underside of the overhang closes the roof from below
        self.emit("soffit", [(-rm, -c, ze - 0.02), (rp, -c, ze - 0.02), (rp, c, ze - 0.02), (-rm, c, ze - 0.02)], out=(0, 0, -1))

    def gable_walls(self, ends):
        hc, hr, eave, ridge = self.hc, self.hr, self.eave, self.ridge
        for end, rr, sg in ((ends[0], -hr, -1), (ends[1], hr, 1)):
            if end == "gable":
                self.emit("wall", [(rr, -hc, eave), (rr, hc, eave), (rr, 0, ridge)], out=(sg, 0, 0))

    # -- chimneys, downpipes
    def chimney(self, r, c, w=0.62, d=0.54, h=1.25):
        zr = self.eave + (self.ridge - self.eave) * max(0.0, 1 - abs(c) / self.hc)
        he = getattr(self, "hip_ends", None)
        if he:            # a stack near a hip stands on the hip plane, which falls from the ridge end to the eave
            ends, rm, rp, tm, tp, ze = he
            if ends[1] == "hip" and r > tp:
                zr = min(zr, self.ridge - (self.ridge - ze) * min(1.0, (r - tp) / max(rp - tp, 0.1)))
            if ends[0] == "hip" and r < -tm:
                zr = min(zr, self.ridge - (self.ridge - ze) * min(1.0, (-tm - r) / max(rm - tm, 0.1)))
        z0, z1 = zr - 0.5, zr + h
        self.box("chimney", r - w / 2, r + w / 2, c - d / 2, c + d / 2, z0, z1)
        self.box("cap", r - w / 2 - 0.05, r + w / 2 + 0.05, c - d / 2 - 0.05, c + d / 2 + 0.05, z1, z1 + 0.09)
        self.box("pot", r - 0.14, r + 0.14, c - 0.12, c + 0.12, z1 + 0.09, z1 + 0.3)
        self.box("cap", r - w / 2 - 0.05, r + w / 2 + 0.05, c - d / 2 - 0.05, c + d / 2 + 0.05, zr + 0.02, zr + 0.14)      # the flashing course

    def downpipe(self, r, c, outn):
        self.box("gutter", r - 0.05, r + 0.05, c - 0.05, c + 0.05, 0.25, self.eave - 0.1)


# --------------------------------------------------------------------------------------------------------------------
# houses and halls


def window_ops(L, floors, eave, n, rng, door_s=None, wh=1.5, ww=1.0, sill0=0.95, plinth=0.0, first_floor_sill=None, kinds=None):
    """Openings on a wall of length L: n bays per floor, a door in the ground floor at bay `door_s` (index) if given."""
    ops = []
    fh = eave / floors
    for i in range(floors):
        for j in range(n):
            c = (j + 0.5) * L / n
            if i == 0 and door_s is not None and j == door_s:
                ops.append(dict(s0=c - 0.55, s1=c + 0.55, z0=0.0, z1=2.15, kind="door"))
                continue
            z0 = i * fh + (sill0 if i == 0 else 0.95 + (first_floor_sill or 0.0))
            z0 = max(z0, plinth + 0.3) if i == 0 else z0
            ops.append(dict(s0=c - ww / 2, s1=c + ww / 2, z0=z0, z1=z0 + wh, kind="win", glass=rng.choice(["glass_a", "glass_a", "glass_b", "glass_c"]),
                            lintel=True))
    return ops


def stains(b: Build, sd, ops, eave, rng, plinth):
    """Weathering with a cause: a streak below each sill (it widens down, hard sides, ragged end), a band under the eaves with a ragged lower edge,
    and rising damp as a tide line above the plinth. Every piece is a convex quad (the OBJ writer fans polygons)."""
    n3 = (sd["n"][0], sd["n"][1], 0.0)
    pr = 0.014
    p = lambda s, z: b.pt(sd, s, z, -pr)
    for o in ops:
        if o.get("kind") != "win" or rng.random() > 0.55:
            continue
        for sgn in (-1, 1):      # streaks start at the sill's drip ends: 8-14 cm wide, 0.6-1.6 m long, widening a little, hard sides
            if rng.random() < 0.35:
                continue
            x = o["s0"] - 0.04 if sgn < 0 else o["s1"] + 0.04
            w0 = rng.uniform(0.04, 0.07)
            w1 = w0 * rng.uniform(1.2, 1.6)
            z1 = o["z0"] - 0.08
            zb = max(plinth + 0.05, z1 - rng.uniform(0.6, 1.6))
            if z1 - zb < 0.3:
                continue
            b.emit("stain", [p(x - w0, z1), p(x + w0, z1), p(x + w1 + rng.uniform(-0.02, 0.03), zb), p(x - w1, zb + 0.04)], out=n3)
    # eaves band: 0.25-0.7 m, hard top (under the gutter), ragged below (one quad per 0.8-1.6 m), interrupted by clean gaps
    s, L = 0.0, sd["L"]
    while s < L - 0.5:
        e = min(L, s + rng.uniform(1.2, 3.2))
        if rng.random() < 0.7:
            x = s
            while x < e - 0.1:
                y = min(e, x + rng.uniform(0.5, 1.1))
                b.emit("stain", [p(x, eave - 0.02), p(y, eave - 0.02), p(y, eave - rng.uniform(0.25, 0.7)), p(x, eave - rng.uniform(0.25, 0.7))], out=n3)
                x = y
        s = e + rng.uniform(0.3, 1.2)
    # rising damp: a wavy tide above the plinth
    if plinth > 0:
        s = 0.0
        while s < L - 0.4:
            e = min(L, s + rng.uniform(1.5, 3.5))
            if rng.random() < 0.75:
                x = s
                while x < e - 0.1:
                    y = min(e, x + rng.uniform(0.4, 0.9))
                    b.emit("stain", [p(x, plinth), p(y, plinth), p(y, plinth + rng.uniform(0.25, 0.8)), p(x, plinth + rng.uniform(0.25, 0.8))], out=n3)
                    x = y
            s = e + rng.uniform(0.2, 0.9)


def plinth_band(b: Build, sd, ops, h, proud=0.035):
    """A pale-stone plinth band 0..h standing proud, broken at doors."""
    spans, pos = [], 0.0
    for o in sorted((o for o in ops if o.get("kind") == "door"), key=lambda o: o["s0"]):
        spans.append((pos, o["s0"] - 0.08))
        pos = o["s1"] + 0.08
    spans.append((pos, sd["L"]))
    for a, c in spans:
        if c - a > 0.2:
            b.box_side(sd, "plinth", a, c, 0.0, h, proud)


def build_house(rect: Rect, spec: dict, uid: str, slots=None):
    """One house or hall from a spec dict (see SPECS): returns the slots. spec keys: eave, ridge, floors, ends, roof_kind, along, n_long, n_end, door, plinth,
    chimneys [(r_fraction, c_fraction)], patches {plane: [(t0, t1, s0, s1)]}, blocks [(r0f, r1f, dz_eave, dz_ridge, ends, roof_kind)], hall."""
    slots = slots if slots is not None else defaultdict(list)
    rng = rng_for(uid)
    blocks = spec.get("blocks")
    if blocks:
        full = Build(rect, defaultdict(list), rng, spec, uid)
        for k, (r0f, r1f, de, dr, ends, rk) in enumerate(blocks):
            r0, r1 = r0f * full.hr, r1f * full.hr
            sub_spec = dict(spec)
            sub_spec.update(along="u", eave=spec["eave"] + de, ridge=spec["ridge"] + dr, ends=ends, roof_kind=rk, blocks=None, chimneys=spec.get("chimneys_by_block", {}).get(k, []),
                            patches=spec.get("patches_by_block", {}).get(k, {}), doors_front=spec.get("doors_by_block", {}).get(k, True))
            quad = [full.W(r0, -full.hc, 0), full.W(r1, -full.hc, 0), full.W(r1, full.hc, 0), full.W(r0, full.hc, 0)]      # u along the ridge
            sub_rect = Rect([(q[0], q[1]) for q in quad])
            build_house(sub_rect, sub_spec, f"{uid}_b{k}", slots)
        return slots
    b = Build(rect, slots, rng, spec, uid)
    ends = spec.get("ends", ("gable", "gable"))
    floors, eave = spec.get("floors", 2), b.eave
    plinth = spec.get("plinth", 0.8)
    sds = b.sides()
    for name, sd in sds.items():
        is_long = name[0] == "c"
        L = sd["L"]
        if spec.get("hall"):
            ops = hall_ops(b, sd, name, spec, rng)
        else:
            n = spec["n_long"] if is_long else spec.get("n_end", 2)
            door = None
            if is_long and spec.get("door") is not None and b.V((sd["n"][0], sd["n"][1], 0))[1] < 0 and spec.get("doors_front", True):
                door = spec["door"] if spec["door"] < n else n // 2
            ops = window_ops(L, floors, eave, n, rng, door_s=door, wh=spec.get("wh", 1.5), ww=spec.get("ww", 1.0), plinth=plinth, kinds=None)
            if not is_long and spec.get("end_windows") == "narrow":
                for o in ops:
                    o["s0"] += 0.15
                    o["s1"] -= 0.15
        b.wall_panel(sd, 0.0, eave, ops)
        for o in ops:
            b.opening(sd, o, depth=spec.get("reveal", 0.2))
            if o.get("kind") == "door":
                b.box_side(sd, "sill", o["s0"] - 0.2, o["s1"] + 0.2, 0.0, 0.16, 0.55)          # the step
        if plinth:
            plinth_band(b, sd, ops, plinth)
        if spec.get("stain", True):
            stains(b, sd, ops, eave, rng, plinth)
        if spec.get("hall"):
            hall_marks(b, sd, name, spec, rng)
    b.gable_walls(ends)
    b.roof(ends, spec.get("patches"))
    for (rf, cf) in spec.get("chimneys", []):
        b.chimney(rf * b.hr, cf * b.hc)
    for sd_name, s_at in spec.get("downpipes", [("c-", 0.04)]):
        sd = sds[sd_name]
        pr = b.pt(sd, sd["L"] * s_at, 0, -0.06)
        b.downpipe(pr[0], pr[1], sd["n"])
    if spec.get("rooflights"):
        rooflights(b, ends, spec["rooflights"])
    if spec.get("monitor"):
        monitor(b, spec["monitor"], uid)
    return slots


def hall_ops(b, sd, name, spec, rng):
    """A hall's openings: the long side that faces the camera gets big loading doors (spec['doors']: fractions of its length) and a row of small windows
    (spec['windows'], fractions); an end that faces the camera gets one big door in the middle. Doors are 3 m wide and 3.3 m tall."""
    ops = []
    vy = b.V((sd["n"][0], sd["n"][1], 0))[1]
    if name[0] == "c":
        if vy < -0.2:
            for f in spec.get("doors", []):
                c = f * sd["L"]
                ops.append(dict(s0=c - 1.5, s1=c + 1.5, z0=0.0, z1=3.3, kind="door"))
            for f in spec.get("windows", []):
                c = f * sd["L"]
                ops.append(dict(s0=c - 0.55, s1=c + 0.55, z0=b.eave - 2.3, z1=b.eave - 1.1, kind="win", glass=rng.choice(["glass_a", "glass_b", "glass_c"])))
                ops.append(dict(s0=c - 0.55, s1=c + 0.55, z0=1.3, z1=2.5, kind="win", glass=rng.choice(["glass_a", "glass_b", "glass_c"])))
    elif vy < -0.1:
        c = sd["L"] / 2
        ops.append(dict(s0=c - 1.6, s1=c + 1.6, z0=0.0, z1=3.5, kind="door", lintel=True))
    return ops


def hall_marks(b: Build, sd, name, spec, rng):
    """Panel joints of a precast-concrete or pilasters of a brick hall: thin joint strips on a 3.5 m grid, or pilaster boxes."""
    mark = spec.get("marks")
    if mark == "panels":
        L = sd["L"]
        k = max(1, int(L // 3.5))
        for i in range(1, k):
            s = i * L / k
            b.box_side(sd, "joint", s - 0.025, s + 0.025, 0.0, b.eave, 0.012)
        b.box_side(sd, "joint", 0.0, L, b.eave * 0.5 - 0.03, b.eave * 0.5 + 0.03, 0.012)
    elif mark == "pilasters":
        L = sd["L"]
        k = max(1, int(L // 4.0))
        for i in range(0, k + 1):
            s = min(max(0.2, i * L / k), L - 0.2)
            b.box_side(sd, "stone", s - 0.25, s + 0.25, 0.0, b.eave, 0.1)
        b.box_side(sd, "stone", 0.0, L, b.eave - 0.4, b.eave - 0.15, 0.06)


def rooflights(b: Build, ends, specs):
    """Pale rooflight rectangles lying on a roof plane: (plane index, t0, t1, s0, s1)."""
    planes, _ze, _x = b.roof_planes(ends)
    for (k, t0, t1, s0, s1) in specs:
        B0, B1, T0, T1, _k = planes[k]
        nrm = unit(cross(sub(B1, B0), sub(T0, B0)))
        if dot(nrm, (0, 0, 1)) < 0:
            nrm = mul(nrm, -1)
        lift = mul(nrm, 0.07)
        pt = lambda t, s: add(lerp(lerp(B0, T0, t), lerp(B1, T1, t), s), lift)
        b.emit("rooflight", [pt(t0, s0), pt(t0, s1), pt(t1, s1), pt(t1, s0)], out=nrm)


def monitor(b: Build, m, uid):
    """A raised monitor (clerestory) on the ridge: a narrow box with its own low gable roof and a rooflight strip on one side."""
    r0, r1 = m["r"][0] * b.hr, m["r"][1] * b.hr
    w, h = m["w"], m["h"]
    z0 = b.ridge - 0.3
    z1 = b.ridge + h
    b.box("wall", r0, r1, -w, w, z0, z1)
    b.beam("ridge", (r0 - 0.15, 0, z1 + 0.5), (r1 + 0.15, 0, z1 + 0.5), 0.2, 0.12)
    for sgn in (-1, 1):
        pts = [(r0 - 0.15, sgn * (w + 0.3), z1 - 0.05), (r1 + 0.15, sgn * (w + 0.3), z1 - 0.05), (r1 + 0.15, 0, z1 + 0.5), (r0 - 0.15, 0, z1 + 0.5)]
        b.emit("roof1", pts, out=(0, sgn, 1))
    for r in (r0, r1):
        b.emit("wall", [(r, -w, z1), (r, w, z1), (r, 0, z1 + 0.5)], out=(1 if r == r1 else -1, 0, 0))
    # the rooflight strip: a band of pale glass under the monitor's eave on the sun side
    b.emit("rooflight", [(r0 + 0.4, -w - 0.02, z0 + 0.6), (r1 - 0.4, -w - 0.02, z0 + 0.6), (r1 - 0.4, -w - 0.02, z1 - 0.4), (r0 + 0.4, -w - 0.02, z1 - 0.4)], out=(0, -1, 0))
    b.emit("rooflight", [(r0 + 0.4, w + 0.02, z0 + 0.6), (r1 - 0.4, w + 0.02, z0 + 0.6), (r1 - 0.4, w + 0.02, z1 - 0.4), (r0 + 0.4, w + 0.02, z1 - 0.4)], out=(0, 1, 0))


# --------------------------------------------------------------------------------------------------------------------
# the specs: one per register id (specs.md). eave/ridge come from the plan; this table holds what the plan does not.
# chimneys are (r, c) as fractions of the half length and half width; patches are {plane index: [(t0, t1, s0, s1)]} repair batches on that plane
# (planes: 0 the +c slope, 1 the -c slope, then the hip ends).

SPECS = {
    "house_sw": dict(floors=2, n_long=5, n_end=3, door=2, roof_kind="tile", plinth=0.8, end_windows="narrow",
                     blocks=[(-1.0, 0.1, 0.0, 0.0, ("hip", "gable"), "tile"), (0.1, 1.0, -0.6, -1.4, ("gable", "gable"), "sheet")],
                     chimneys_by_block={0: [(-0.45, 0.0), (-0.1, 0.0), (0.3, 0.0), (0.75, 0.0), (-0.7, -0.3)], 1: [(0.0, 0.0), (0.6, 0.0)]},
                     patches_by_block={1: {0: [(0.0, 1.0, 0.7, 1.0)], 1: [(0.0, 1.0, 0.0, 0.3)]}, 0: {1: [(0.45, 0.8, 0.1, 0.35)]}}, downpipes=[("c-", 0.02), ("r-", 0.95)]),
    "house_yellow": dict(floors=2, n_long=5, n_end=2, door=2, roof_kind="tile", ends=("gable", "gable"), plinth=0.9, end_windows="narrow",
                         chimneys=[(-0.72, 0.0), (-0.6, 0.0), (-0.05, 0.0), (0.55, 0.0), (0.96, 0.0)], patches={0: [(0.1, 0.4, 0.55, 0.8)]}, downpipes=[("c-", 0.97), ("r+", 0.05)]),
    "house_green": dict(floors=2, n_long=5, n_end=2, door=3, roof_kind="tile", ends=("gable", "hip"), plinth=0.8, end_windows="narrow",
                        chimneys=[(-0.4, 0.0), (0.08, 0.0), (-0.9, 0.0)], patches={0: [(0.3, 0.55, 0.2, 0.45)], 2: [(0.35, 0.65, 0.35, 0.65)]}, downpipes=[("c-", 0.96)]),
    "house_brick_r": dict(floors=2, n_long=3, n_end=2, door=1, roof_kind="tile", ends=("hip", "gable"), plinth=0.7, end_windows="narrow",
                          chimneys=[(0.4, 0.0)], patches={0: [(0.0, 0.5, 0.0, 0.3)], 1: [(0.4, 0.8, 0.5, 0.8)]}, downpipes=[("c-", 0.97)]),
    "house_green_r": dict(floors=2, n_long=3, n_end=2, door=1, roof_kind="tile", ends=("hip", "hip"), plinth=0.7, end_windows="narrow",
                          chimneys=[(-0.2, 0.0), (0.4, 0.0), (0.1, -0.5)], patches={0: [(0.4, 0.7, 0.4, 0.7)]}, downpipes=[("c-", 0.96)]),
    "house_brown_r": dict(floors=2, n_long=3, n_end=2, door=1, roof_kind="tile", ends=("hip", "gable"), plinth=0.6, end_windows="narrow",
                          chimneys=[(0.0, 0.0), (0.7, 0.0), (-0.5, 0.0)], patches={0: [(0.2, 0.5, 0.0, 0.4)]}, downpipes=[("c-", 0.96)]),
    "house_bottom_r": dict(floors=2, n_long=2, n_end=1, door=None, roof_kind="tile", ends=("hip", "hip"), plinth=0.6, chimneys=[(0.2, 0.0)], patches={}, downpipes=[]),
    "hall_a": dict(floors=1, n_long=0, roof_kind="sheet", ends=("gable", "gable"), plinth=0.5, hall=True, marks="panels", doors=[0.3], windows=[0.5, 0.62, 0.74, 0.86],
                   rooflights=[(0, 0.55, 0.9, 0.08, 0.16), (0, 0.55, 0.9, 0.22, 0.30), (0, 0.55, 0.9, 0.36, 0.44), (0, 0.55, 0.9, 0.5, 0.58), (0, 0.55, 0.9, 0.64, 0.72)],
                   patches={0: [(0.0, 0.4, 0.8, 1.0)], 1: [(0.3, 1.0, 0.1, 0.2)]}, downpipes=[("c-", 0.03), ("c-", 0.5)]),
    "hall_b_brick": dict(floors=1, n_long=0, roof_kind="sheet", ends=("gable", "gable"), plinth=0.5, hall=True, marks="pilasters", doors=[0.18, 0.9], windows=[0.4, 0.55, 0.7],
                         monitor=dict(r=(-0.35, 0.55), w=1.9, h=1.6), patches={0: [(0.0, 0.5, 0.0, 0.25)], 1: [(0.2, 0.9, 0.6, 0.9)]}, downpipes=[("c-", 0.03)]),
}


# --------------------------------------------------------------------------------------------------------------------
# flat roofs, shop bays, the church


def flat_roof(b: Build, parapet=0.35):
    """A flat roof: a slab at the eave with a parapet 0.35 m tall (stone coping) and a slight fall to the back (a rooflight-free bitumen or sheet roof)."""
    hr, hc, e = b.hr + 0.06, b.hc + 0.06, b.eave
    b.emit("roof1", [(-hr, -hc, e), (hr, -hc, e), (hr, hc, e), (-hr, hc, e)], out=(0, 0, 1))
    for (r0, r1, c0, c1) in ((-hr, hr, -hc, -hc + 0.22), (-hr, hr, hc - 0.22, hc), (-hr, -hr + 0.22, -hc, hc), (hr - 0.22, hr, -hc, hc)):
        b.box("wall", r0, r1, c0, c1, e, e + parapet)
        b.box("stone", r0 - 0.03, r1 + 0.03, c0 - 0.03, c1 + 0.03, e + parapet, e + parapet + 0.07)


def shop_bay(rect: Rect, spec: dict, uid: str, front_dir, slots=None):
    """One bay of the shop row: a single-storey block with its roof, a shopfront under a fascia on the side that faces `front_dir` (a world unit vector
    pointing to the square), an awning on some bays, pavement and kerb in front. spec: eave, ridge, roof ('flat', 'gable', 'hip'), roof_kind, fascia, awning,
    chimneys, patches."""
    slots = slots if slots is not None else defaultdict(list)
    spec = dict(spec)
    spec.setdefault("along", "u")
    b = Build(rect, slots, rng_for(uid), spec, uid)
    rng = b.rng
    eave = b.eave
    sds = b.sides()
    front = max(sds, key=lambda k: b.V((sds[k]["n"][0], sds[k]["n"][1], 0))[0] * front_dir[0] + b.V((sds[k]["n"][0], sds[k]["n"][1], 0))[1] * front_dir[1])
    for name, sd in sds.items():
        L = sd["L"]
        ops = []
        if name == front:
            nb = max(1, round((L - 1.0) / 3.4))
            door_k = rng.randrange(nb)
            for k in range(nb):
                c = 0.5 + (k + 0.5) * (L - 1.0) / nb
                w = (L - 1.0) / nb
                if k == door_k:
                    ops.append(dict(s0=c - 0.65, s1=c + 0.65, z0=0.0, z1=2.4, kind="door"))
                else:
                    ops.append(dict(s0=c - w / 2 + 0.35, s1=c + w / 2 - 0.35, z0=0.55, z1=2.7, kind="shop", glass=rng.choice(["glass_a", "glass_c", "glass_b"]), sill=False, fw=0.09))
        elif name[0] == "r" and rng.random() < 0.5:
            ops.append(dict(s0=sd["L"] / 2 - 0.4, s1=sd["L"] / 2 + 0.4, z0=eave - 2.0, z1=eave - 0.9, kind="win", glass="glass_a"))
        b.wall_panel(sd, 0.0, eave, ops)
        for o in ops:
            b.opening(sd, o, depth=0.2)
        if name == front:
            b.box_side(sd, "fascia", 0.0, L, 2.95, 3.7, 0.14)                   # the fascia: a dark or brick-pink board over the shopfronts
            b.box_side(sd, "stone", 0.0, L, 0.0, 0.3, 0.04)                      # stall riser plinth
            if spec.get("awning"):
                for o in ops:
                    if o["kind"] == "shop":
                        p = lambda s, z, d=0.0: b.pt(sd, s, z, -d)
                        b.emit("awning", [p(o["s0"] - 0.2, 2.95, 0.14), p(o["s1"] + 0.2, 2.95, 0.14), p(o["s1"] + 0.2, 2.5, 1.1), p(o["s0"] - 0.2, 2.5, 1.1)], out=(sd["n"][0], sd["n"][1], 1.0))
            # pavement 3 m wide with a kerb on its outer edge, and the step to the door
            b.box_side(sd, "pave", -1.5, L + 1.5, -0.02, 0.1, 3.0)
            b.box_side(sd, "kerb", -1.5, L + 1.5, -0.02, 0.15, 3.0 + 0.18)
            b.box_side(sd, "pave", -1.5, L + 1.5, -0.02, 0.1, 3.0)
    roof = spec.get("roof", "gable")
    if roof == "flat":
        flat_roof(b)
    else:
        ends = ("gable", "gable") if roof == "gable" else ("hip", "hip")
        b.gable_walls(ends)
        b.roof(ends, spec.get("patches"), ov=0.3)
    for (rf, cf) in spec.get("chimneys", []):
        b.chimney(rf * b.hr, cf * b.hc, w=0.55, d=0.5, h=1.1)
    return slots


def spire(rect: Rect, z_top: float, height: float, uid: str, slots=None, r_k=1.05):
    """An octagonal spire on a tower: eight faces with slate courses as geometry, a cross at the apex."""
    slots = slots if slots is not None else defaultdict(list)
    spec = dict(eave=z_top, ridge=z_top + height, along="long")
    b = Build(rect, slots, rng_for(uid), spec, uid)
    rb = min(rect.lu, rect.lw) / 2 * r_k
    # a plinth under it: the octagon stands on the tower's roof slab
    pts = [(rb * math.cos(math.pi / 8 + k * math.pi / 4), rb * math.sin(math.pi / 8 + k * math.pi / 4), z_top) for k in range(8)]
    apex = (0, 0, z_top + height)
    for k in range(8):
        a, c = pts[k], pts[(k + 1) % 8]
        b.plane_cover((a, c, apex, apex, "side"), f"{uid}{k}", "tile", ())
    b.beam("pot", (0, 0, z_top + height - 0.2), (0, 0, z_top + height + 1.6), 0.09, 0.09)
    b.beam("pot", (-0.45, 0, z_top + height + 1.15), (0.45, 0, z_top + height + 1.15), 0.09, 0.09)
    return slots


def church_nave(rect: Rect, spec: dict, uid: str, slots=None):
    """The nave: brick with buttresses between round-headed windows, a gabled facade (portal with a stone surround and steps, a rose window, two lancets,
    a stone band along the rake), a slate gable roof. Facade on the side 'r-' (the short side; the steps stand at the -w end of the plan)."""
    slots = slots if slots is not None else defaultdict(list)
    spec = dict(spec)
    b = Build(rect, slots, rng_for(uid), spec, uid)
    rng = b.rng
    eave = b.eave
    sds = b.sides()
    for name, sd in sds.items():
        L = sd["L"]
        ops = []
        if name == "r-":
            ops.append(dict(s0=L / 2 - 1.25, s1=L / 2 + 1.25, z0=0.0, z1=4.7, kind="door", arch=True))
            for sgn in (-1, 1):
                c = L / 2 + sgn * 3.6
                ops.append(dict(s0=c - 0.55, s1=c + 0.55, z0=2.4, z1=5.7, kind="win", arch=True, glass=rng.choice(["glass_a", "glass_b"]), sill=False))
        elif name[0] == "c":
            n = 3
            for j in range(n):
                c = (j + 0.5) * L / n
                ops.append(dict(s0=c - 0.65, s1=c + 0.65, z0=2.6, z1=6.7, kind="win", arch=True, glass=rng.choice(["glass_a", "glass_b", "glass_c"]), sill=False))
        b.wall_panel(sd, 0.0, eave, ops)
        for o in ops:
            b.opening(sd, o, depth=0.3)
        b.box_side(sd, "plinth", 0.0, L, 0.0, 0.9, 0.05)
        if name[0] == "c":
            n = 3
            for j in range(n + 1):
                s = min(max(0.35, j * L / n), L - 0.35)
                b.box_side(sd, "stone", s - 0.4, s + 0.4, 0.0, eave - 1.2, 0.55)
                b.box_side(sd, "stone", s - 0.4, s + 0.4, eave - 1.2, eave - 1.0, 0.62)
            b.box_side(sd, "stone", 0.0, L, eave - 0.35, eave - 0.1, 0.1)         # eaves corbel band
        stains(b, sd, [], eave, rng, 0.9)
        if name == "r-":
            # rose window: a stone ring and a dark disc on the gable
            n3 = (sd["n"][0], sd["n"][1], 0.0)
            cz, cs, rad = 8.1, L / 2, 0.95
            for i in range(12):
                a0, a1 = 2 * math.pi * i / 12, 2 * math.pi * (i + 1) / 12
                p = lambda r_, th: b.pt(sd, cs + r_ * math.cos(th), cz + r_ * math.sin(th), -0.04)
                b.emit("stone", [p(rad, a0), p(rad, a1), p(rad + 0.16, a1), p(rad + 0.16, a0)], out=n3)
                b.emit("glass_a", [b.pt(sd, cs, cz, -0.03), p(rad, a0), p(rad, a1)], out=n3)
            # steps: five, the lowest farthest out (0.15 m rise)
            for j in range(5):
                b.box_side(sd, "stone", L / 2 - 2.0, L / 2 + 2.0, 0.0, 0.15 * (j + 1), 0.5 * (5 - j))
            b.box_side(sd, "stone", L / 2 - 1.7, L / 2 + 1.7, 5.0, 5.15, 0.12)       # hood over the portal
    b.gable_walls(("gable", "gable"))
    b.roof(("gable", "gable"), spec.get("patches"), ov=0.45)
    for sgn in (-1, 1):                        # stone band along the facade's rake
        b.beam("stone", (-b.hr - 0.02, sgn * (b.hc + 0.0), eave), (-b.hr - 0.02, 0, b.ridge), 0.18, 0.2)
    return slots


def church_tower(rect: Rect, spec: dict, uid: str, z_foot: float, slots=None):
    """The tower: three stages (plain base with a small window, middle with a string course, belfry with two louvred round-headed openings per face),
    a stone band under the roof slab; the spire is a separate register object (`spire`)."""
    slots = slots if slots is not None else defaultdict(list)
    spec = dict(spec)
    b = Build(rect, slots, rng_for(uid), dict(spec, ridge=spec["eave"]), uid)
    rng = b.rng
    eave = b.eave
    for name, sd in b.sides().items():
        L = sd["L"]
        ops = [dict(s0=L / 2 - 0.4, s1=L / 2 + 0.4, z0=z_foot + 3.2, z1=z_foot + 4.8, kind="win", arch=True, glass="glass_a", sill=False)]
        for f in (0.3, 0.7):
            ops.append(dict(s0=L * f - 0.5, s1=L * f + 0.5, z0=eave - 5.4, z1=eave - 1.9, kind="louvre", arch=True))
        b.wall_panel(sd, z_foot, eave, ops)
        for o in ops:
            b.opening(sd, o, depth=0.3)
        for z in (z_foot + 6.0, z_foot + 11.0):
            b.box_side(sd, "stone", 0.0, L, z, z + 0.25, 0.1)
        b.box_side(sd, "stone", 0.0, L, eave - 0.7, eave - 0.45, 0.14)
        b.box_side(sd, "stone", 0.0, 0.5, z_foot, eave, 0.08)           # corner quoins
        b.box_side(sd, "stone", L - 0.5, L, z_foot, eave, 0.08)
        stains(b, sd, [], eave, rng, z_foot + 0.9)
    e = eave
    b.emit("roof1", [(-b.hr - 0.1, -b.hc - 0.1, e), (b.hr + 0.1, -b.hc - 0.1, e), (b.hr + 0.1, b.hc + 0.1, e), (-b.hr - 0.1, b.hc + 0.1, e)], out=(0, 0, 1))
    return slots
