"""TownEdge ground maps (#731): the splat masks and the large-scale variation texture, drawn from the register's ground entries.

    python tools/unreal/town_edge_ground.py write [--out Saved/TownEdge/ground]

Writes, under the output folder (default `Saved/TownEdge/ground`, git-ignored):
  mask_a.png   RGBA: R dry grass, G leaf litter, B garden soil, A gravel yard
  mask_b.png   RGBA: R stubble field, G dirt path, B dark mud, A (unused, 0)
  vary.png     one grey channel of large-scale variation (value noise, seamless, 256 px = one 1/1 tile) the material samples at 150 m and 37 m
  means.json   mean linear colour of each CC0 set the ground material uses (the material divides by it, so a tint is the calibrated albedo)
  extent.json  world rectangle (metres) the masks cover: outside it the material falls back to green grass

Class weights are painted from the register's polygons with soft edges (a Gaussian blur of 2 px = 1.5 m), so no patch has a polygon edge; garden
beds are dug rows laid inside the garden polygons. Pure Python (numpy, Pillow), seeded, no engine. The masks are the ground's *layout*; every
look value (texture, tint, roughness) is in setup_town_edge.py. No third-party image is read here except the CC0 colour maps for their mean.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import town_edge_plots as plots  # noqa: E402
PLAN = HERE / "town_edge_plan.json"


def _folder(env):
    """A folder named by an environment variable (CONTENTION_CC0: the ambientCG folder, CLAUDE.md "Machines"; CONTENTION_R21: our #705 sets), or None."""
    v = os.environ.get(env)
    return pathlib.Path(v) if v else None


CC0 = _folder("CONTENTION_CC0")
EXTENT = (-520.0, -120.0, 520.0, 1250.0)       # x0, y0, x1, y1 in metres
PX_M = 0.5                                    # metres per mask pixel

# the sets the ground uses: id of the CC0 folder per material class (setup_town_edge.py reads the same table through means.json)
SETS = {"grass": "Grass004", "litter": "ScatteredLeaves009", "soil": "Ground106", "gravel": "Ground108", "stubble": "Ground109", "path": "Ground112",
        "mud": "Ground110", "cobble": "PavingStones151", "asphalt": "Asphalt031", "walk": "Concrete034", "ballast": "Gravel043"}


def srgb_to_lin(a):
    a = a / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


R21 = _folder("CONTENTION_R21")        # our own generated sets (#705): wall and roof surfaces (.../assets-r21-materials/sets)
R21_SETS = ("LimeRender", "FiredBrick", "ClayTile", "ProfileSheet")


def means():
    if CC0 is None or R21 is None:
        raise SystemExit("set CONTENTION_CC0 (the ambientCG folder) and CONTENTION_R21 (the #705 sets folder, assets-r21-materials/sets) before writing the ground maps")
    out = {}
    for k, name in SETS.items():
        im = Image.open(CC0 / name / f"{name}_2K-JPG_Color.jpg").convert("RGB").resize((256, 256), Image.BILINEAR)
        out[k] = [float(v) for v in srgb_to_lin(np.asarray(im, dtype=np.float64)).reshape(-1, 3).mean(0)]
    for name in R21_SETS:
        im = Image.open(R21 / name / "BC.png").convert("RGB").resize((256, 256), Image.BILINEAR)
        out["r21_" + name] = [float(v) for v in srgb_to_lin(np.asarray(im, dtype=np.float64)).reshape(-1, 3).mean(0)]
    return out


def to_px(p):
    return ((p[0] - EXTENT[0]) / PX_M, (EXTENT[3] - p[1]) / PX_M)       # image row 0 is the north edge


def paint(draw, poly, value=255):
    draw.polygon([to_px(p) for p in poly], fill=value)


def point_in(pt, poly):
    x, y = pt
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def dug_rows(draw, poly, rng, angle_deg=-8.0, row=1.1, gap=1.5):
    """Dug garden rows (soil) across a polygon, a few left fallow: a row is a long thin quad along `angle_deg`."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    a = math.radians(angle_deg)
    u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    reach = max(max(xs) - min(xs), max(ys) - min(ys))
    k = -reach / 2
    while k < reach / 2:
        if rng.random() < 0.7:
            seg = []
            t = -reach / 2
            while t < reach / 2:
                p = (cx + u[0] * t + w[0] * k, cy + u[1] * t + w[1] * k)
                if point_in(p, poly):
                    seg.append(t)
                t += 1.0
            if len(seg) > 3:
                t0, t1 = seg[0], seg[-1]
                if rng.random() < 0.4:
                    t1 = t0 + (t1 - t0) * rng.uniform(0.4, 0.9)
                q = [(cx + u[0] * t0 + w[0] * (k - row / 2), cy + u[1] * t0 + w[1] * (k - row / 2)), (cx + u[0] * t1 + w[0] * (k - row / 2), cy + u[1] * t1 + w[1] * (k - row / 2)),
                     (cx + u[0] * t1 + w[0] * (k + row / 2), cy + u[1] * t1 + w[1] * (k + row / 2)), (cx + u[0] * t0 + w[0] * (k + row / 2), cy + u[1] * t0 + w[1] * (k + row / 2))]
                paint(draw, q)
        k += row + gap


def value_noise(n, cells, seed):
    """Seamless value noise on an n x n grid: bilinear on a cells x cells lattice that wraps."""
    rng = np.random.default_rng(seed)
    lat = rng.random((cells, cells))
    xs = np.linspace(0, cells, n, endpoint=False)
    i0 = np.floor(xs).astype(int)
    f = xs - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % cells
    a = lat[np.ix_(i0, i0)] * (1 - f)[None, :] * (1 - f)[:, None]
    b = lat[np.ix_(i0, i1)] * f[None, :] * (1 - f)[:, None]
    c = lat[np.ix_(i1, i0)] * (1 - f)[None, :] * f[:, None]
    d = lat[np.ix_(i1, i1)] * f[None, :] * f[:, None]
    return a + b + c + d


def facade_tile(n=512, seed=11):
    """A 12 x 12 m panel-block facade, 4 bays by 4 storeys (3 m each): pale panel, dark window openings (1.4 x 1.5 m, sill 0.9 m) in shades that
    differ per window, a slightly lighter floor band under each row, joints every bay. Our own pattern, drawn here: the far blocks' window banding.
    v runs up the wall (row 0 is the top), so floor lines are at multiples of 3 m from the bottom."""
    rng = random.Random(seed)
    im = Image.new("RGB", (n, n), (176, 174, 168))
    d = ImageDraw.Draw(im)
    px = n / 12.0
    for storey in range(4):
        y_bot = n - storey * 3 * px
        d.rectangle([0, y_bot - 0.45 * px, n, y_bot - 0.2 * px], fill=(190, 188, 182))             # floor band
        for bay in range(4):
            x0 = bay * 3 * px + 0.8 * px
            shade = rng.choice([(40, 46, 54), (58, 66, 76), (34, 38, 44), (84, 96, 108), (46, 50, 52)])
            d.rectangle([x0, y_bot - 2.4 * px, x0 + 1.4 * px, y_bot - 0.9 * px], fill=shade)
            d.line([x0, y_bot - 0.9 * px, x0 + 1.4 * px, y_bot - 0.9 * px], fill=(204, 202, 196), width=max(1, int(px * 0.12)))      # a pale sill
            d.line([x0 + 0.7 * px, y_bot - 2.4 * px, x0 + 0.7 * px, y_bot - 0.9 * px], fill=(150, 150, 148), width=max(1, int(px * 0.07)))  # the mullion
        for bay in range(5):
            xj = bay * 3 * px
            d.line([xj, y_bot - 3 * px, xj, y_bot], fill=(150, 148, 144), width=1)                      # panel joints
    return im


def write(out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    by = {o["id"]: o for o in plan["objects"]}
    w = int((EXTENT[2] - EXTENT[0]) / PX_M)
    h = int((EXTENT[3] - EXTENT[1]) / PX_M)
    rng = random.Random(731)
    layers = {k: Image.new("L", (w, h), 0) for k in ("dry", "litter", "soil", "gravel", "stubble", "path", "mud")}
    draw = {k: ImageDraw.Draw(v) for k, v in layers.items()}

    def poly(oid):
        return [(p[0], p[1]) for p in by[oid]["world"]]

    paint(draw["gravel"], poly("yard"))
    for oid in ("garden_beds_r", "plots_mid_l"):
        paint(draw["dry"], poly(oid), 140)
    # the patchwork of plots (town_edge_plots.py, the same plots the fences, hedges and sheds are built from): beds in dug rows, orchards on leaf litter, fallow
    # plots in dry grass, an earth path round every plot
    gardens = plots.garden_plots(plan["objects"])
    for oid, ps in gardens.items():
        paint(draw["dry"], poly(oid), 150)
        for pl in ps:
            q = pl["quad"]
            if pl["use"] == "beds":
                dug_rows(draw["soil"], q, rng, angle_deg=pl["rows_angle"], row=1.5, gap=1.1)      # beds wide enough to read at the match camera (a bed of 0.9 m was under 2 px, #735)
                paint(draw["dry"], q, 60)
            elif pl["use"] == "orchard":
                paint(draw["litter"], q, 150)
            else:
                paint(draw["dry"], q, 255)
            for k in range(4):
                a, b = q[k], q[(k + 1) % 4]
                cx, cy = pl["centre"]
                mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                ln = math.hypot(mx - cx, my - cy) or 1.0
                o = 0.9
                draw["path"].line([to_px((a[0] + (mx - cx) / ln * o, a[1] + (my - cy) / ln * o)), to_px((b[0] + (mx - cx) / ln * o, b[1] + (my - cy) / ln * o))], fill=230, width=max(1, int(1.2 / PX_M)))
    paint(draw["stubble"], poly("field_far_r"))
    # the districts' green between the roofs: dry grass patches; leaf litter and mud under the rail-side scrub and the left belt
    for oid in ("scrub_rail_l", "scrub_rail_r", "belt_mid_l", "belt_gardens_r"):
        paint(draw["litter"], poly(oid), 255)
    # the canopy groups of pass 4 (#733): leaf litter under the crowns, thinner where the group is a row of street trees
    for oid in ("street_trees_l", "yard_trees_l", "av_trees_far_r", "church_trees"):
        paint(draw["litter"], poly(oid), 190)
    # no lawn of one grass: slow dry and litter blotches over the open ground (a mown patch, a dry one, a swept one), the scale of a plot or two
    for k, (cells, seed, layer, thr) in enumerate(((70, 41, "dry", 0.52), (90, 43, "litter", 0.64))):
        n = value_noise(256, cells, seed)
        img = Image.fromarray(((n > thr) * 200).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        layers[layer] = Image.fromarray(np.maximum(np.asarray(layers[layer]), np.asarray(img)))
        draw[layer] = ImageDraw.Draw(layers[layer])
    # leaf litter under every tree of the register: a disc 0.9 x the crown's radius (the crown's width is the outline's, taken to metres through the camera)
    cam = plan["camera"]
    f = (plan["frame"][0] / 2) / math.tan(math.radians(cam["hfov"]) / 2)
    for o in plan["objects"]:
        if o["kind"] == "tree":
            xs_px = [q[0] for q in o["outline"]]
            r = max(2.0, (max(xs_px) - min(xs_px)) / 2 * o["distance_m"] / f * 0.9)
            bx, by_ = o["base_world"]
            c0, r0 = to_px((bx - r, by_ + r))
            c1, r1 = to_px((bx + r, by_ - r))
            draw["litter"].ellipse([c0, r0, c1, r1], fill=235)
    # the rail formation: a worn strip (mud) each side of the ballast, dry grass beyond it
    rail = by["rail_line"]["centre"]
    for off, band in ((-5.5, ("mud", 5)), (5.5, ("mud", 5))):
        pts = []
        for i, p in enumerate(rail):
            a = rail[max(0, i - 1)]
            b = rail[min(len(rail) - 1, i + 1)]
            t = (b[0] - a[0], b[1] - a[1])
            ln = math.hypot(*t) or 1.0
            pts.append((p[0] + t[1] / ln * off, p[1] - t[0] / ln * off))
        d = draw[band[0]]
        d.line([to_px(p) for p in pts], fill=200, width=int(band[1] / PX_M))
    # the avenue's verges: dry tall grass and worn earth along both walks
    for oid, side in (("avenue_walk_l", -1), ("avenue_walk_r", 1)):
        pts = by[oid]["world"]
        n = len(pts) // 2
        edge = pts[:n] if side < 0 else pts[n:][::-1]
        pts2 = []
        for i, p in enumerate(edge):
            a = edge[max(0, i - 1)]
            b = edge[min(len(edge) - 1, i + 1)]
            t = (b[0] - a[0], b[1] - a[1])
            ln = math.hypot(*t) or 1.0
            pts2.append((p[0] - t[1] / ln * 3.0 * side, p[1] + t[0] / ln * 3.0 * side))
        draw["dry"].line([to_px(p) for p in pts2], fill=255, width=int(7 / PX_M))
    # earth paths: between the gardens (target: a track along the right plots), a footpath beside the rail fence
    for pts in (([(58.0, 48.0), (70.0, 56.0), (95.0, 70.0), (125.0, 84.0)], 2.0), ([(-52.0, 40.0), (-48.0, 90.0), (-44.0, 140.0)], 1.6)):
        draw["path"].line([to_px(p) for p in pts[0]], fill=255, width=int(pts[1] / PX_M), joint="curve")
    # blur: soft patch edges, 2 px (1.5 m); then a wobble: the edge is moved by low-frequency noise so no boundary is a smooth curve
    wob = value_noise(256, 24, 5)
    wob_img = Image.fromarray((wob * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    wob_a = np.asarray(wob_img, dtype=np.float32) / 255.0 - 0.5
    arrays = {}
    for k, im in layers.items():
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
        a = np.clip((a - 0.5 + wob_a * 0.5) * 3.2 + 0.5, 0, 1)      # the threshold moves with the noise, and the edge stays soft (slope 3.2)
        arrays[k] = (a * 255).astype(np.uint8)
    mask_a = np.stack([arrays["dry"], arrays["litter"], arrays["soil"], arrays["gravel"]], -1)
    mask_b = np.stack([arrays["stubble"], arrays["path"], arrays["mud"], np.zeros((h, w), np.uint8)], -1)
    Image.fromarray(mask_a, "RGBA").save(out / "mask_a.png")
    Image.fromarray(mask_b, "RGBA").save(out / "mask_b.png")
    v = 0.55 * value_noise(256, 3, 1) + 0.30 * value_noise(256, 9, 2) + 0.15 * value_noise(256, 27, 3)
    v = (v - v.min()) / (v.max() - v.min())
    Image.fromarray((v * 255).astype(np.uint8), "L").save(out / "vary.png")
    facade = facade_tile()
    facade.save(out / "facade.png")
    Image.new("RGB", (8, 8), (128, 128, 255)).save(out / "flat_n.png")
    fm = srgb_to_lin(np.asarray(facade.resize((128, 128)), dtype=np.float64)).reshape(-1, 3).mean(0)
    (out / "means.json").write_text(json.dumps({"sets": SETS, "mean_linear": {**means(), "facade": [float(x) for x in fm]}}, indent=1), encoding="utf-8")
    (out / "extent.json").write_text(json.dumps({"x0": EXTENT[0], "y0": EXTENT[1], "x1": EXTENT[2], "y1": EXTENT[3], "px_m": PX_M, "size": [w, h]}), encoding="utf-8")
    print(f"wrote {out}: masks {w} x {h} px at {PX_M} m")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "write":
        raise SystemExit(__doc__)
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else str(HERE.parents[1] / "Saved" / "TownEdge" / "ground")
    write(out)
