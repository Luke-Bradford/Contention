"""Match report (#725): how far a game capture is from a target image, object for object.

The PO's test is spot the difference. A scene is rebuilt from a target frame, every object a viewer can single out is in
a register (`references/scene.md` section 1a of the photoreal-art skill), and this tool measures, from the frozen match
camera, how far each registered object is from where the target has it. Plain Python (numpy and Pillow); the engine only
supplies the pictures.

    python tools/art/match_report.py report --target target.png --game game.png --ids ids.png \
        --register register.json --out D:/Contention/work/725/report [--scene-ids ids.json]
    python tools/art/match_report.py overlay --target target.png --game game.png --out overlay.png [--alpha 0.5]

Inputs of `report`
  --target    the target image (any size; it is resized to the game capture's).
  --game      the engine capture from the match camera (`camera.json`).
  --ids       the per-object id capture from the same camera: each registered object drawn in its flat id colour, nothing
              else drawn, no fog, no post process, no anti-aliasing (`Contention.IdCapture` in the engine). Black is
              background. Colours are `id_colour(n)` for the n-th register object, or whatever --scene-ids says.
  --register  JSON, written beside the scene's setup script:
      {"frame": [1920, 1080],                               pixel size the outlines are drawn in (default: the target's)
       "tolerance": {"near": {"offset": 0.02, "iou": 0.6},  per depth tier: gate on the centre offset (share of frame size)
                     "mid":  {"offset": 0.02, "iou": 0.6},  and on the outline overlap; these are the first-pass numbers
                     "far":  {"offset": 0.03, "iou": 0.5}}, of the skill (a provisional gate)
       "coverage_gate_pp": 10,                              land-use coverage: percentage points allowed per class and tier
       "offset_only_classes": ["canopy", "people"],         optional (lead ruling, #731): stand-ins (a ball for a tree) are gated on the centre
                                                            offset only; their overlap is reported, not gated
       "objects": [{"id": "house_a", "class": "roofs", "tier": "near", "outline": [[x, y], ...]}, ...]}
  --scene-ids optional `ids.json` the engine wrote when it applied the id capture ({"house_a": [r, g, b], ...}): the objects
              the scene actually has. Without it the scene is taken to be whatever shows up in the id capture.

Outputs (in --out)
  blur_pair.png            target | game in colour, greyscale and greyscale blurred at two radii (sigma 8 and 24 px at 1920 wide)
  outlines.png             the game frame with every registered outline over it (green: within tolerance, red: not)
  report.txt, report.json  per object: centre offset (dx, dy and their larger as a share of frame width and height), outline
                           overlap (intersection over union); the worst ten; objects in the register but not in the scene
                           (and not visible), and the reverse
  bands.txt                per depth tier: p5 / p50 / p95 brightness, and land-use coverage against the register's classes
  pair_target.png, pair_game.png   the same size, for the look page's drag slider
Exit status 0 only if every gate holds (no mismatched object, every object within tolerance, coverage within its points).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw

DEFAULT_TOLERANCE = {
    "near": {"offset": 0.02, "iou": 0.6},
    "mid": {"offset": 0.02, "iou": 0.6},
    "far": {"offset": 0.03, "iou": 0.5},
}
TIERS = ("near", "mid", "far")
SIGMAS_1920 = (8.0, 24.0)
COVERAGE_GATE_PP = 10.0
ID_TOLERANCE = 16       # per-channel distance to an id colour that still counts as that object (ids are 51 apart)
MIN_VISIBLE_PX = 16     # fewer id pixels than this is noise, not an object: the object is not visible from the camera
UNREGISTERED_MIN_SHARE = 5e-4   # an unknown colour must cover this share of the frame to be reported (a few hundred edge-blend pixels are not an object)


def id_colour(n: int) -> tuple[int, int, int]:
    """The flat colour of the n-th registered object (n from 1; black is the background): base 6, 51 apart per channel.
    The engine's `Contention.IdCapture` uses the same table; 215 objects at most."""
    if not 1 <= n <= 215:
        raise ValueError(f"id colours exist for objects 1..215, got {n}")
    return (n % 6 * 51, n // 6 % 6 * 51, n // 36 % 6 * 51)


# --------------------------------------------------------------------------------------------------------------------
# Images and masks

def load_rgb(path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def resize_rgb(img: np.ndarray, size: tuple[int, int], nearest: bool = False) -> np.ndarray:
    """size = (width, height)."""
    if (img.shape[1], img.shape[0]) == tuple(size):
        return img
    method = Image.NEAREST if nearest else Image.LANCZOS
    return np.asarray(Image.fromarray(img).resize(size, method), dtype=np.uint8)


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = c.astype(np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb8(v: np.ndarray) -> np.ndarray:
    v = np.clip(v, 0.0, 1.0)
    e = np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)
    return np.round(e * 255.0).astype(np.uint8)


def luminance(img: np.ndarray) -> np.ndarray:
    """Linear-light luminance, Rec. 709 weights on the decoded sRGB channels: 0..1."""
    lin = srgb_to_linear(img)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def gaussian_blur(plane: np.ndarray, sigma: float) -> np.ndarray:
    """Separable Gaussian of a float plane (edges repeat). Pure numpy: one pass per kernel tap."""
    radius = max(1, int(round(3.0 * sigma)))
    taps = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    taps /= taps.sum()
    out = plane.astype(np.float64)
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        padded = np.pad(out, pad, mode="edge")
        acc = np.zeros_like(out)
        for k, w in enumerate(taps):
            acc += w * (padded[k:k + out.shape[0]] if axis == 0 else padded[:, k:k + out.shape[1]])
        out = acc
    return out


def rasterise(outline, frame: tuple[int, int], size: tuple[int, int]) -> np.ndarray:
    """Boolean mask (height, width = size reversed) of a polygon given in `frame` pixels, scaled to `size`.
    Pillow fills the boundary too, so the rectangle (10,10)-(49,29) is 40 x 20 pixels."""
    sx, sy = size[0] / frame[0], size[1] / frame[1]
    pts = [(x * sx, y * sy) for x, y in outline]
    canvas = Image.new("L", size, 0)
    ImageDraw.Draw(canvas).polygon(pts, fill=1)
    return np.asarray(canvas, dtype=bool)


def id_mask(ids: np.ndarray, colour, tol: int = ID_TOLERANCE) -> np.ndarray:
    """Pixels of the id capture in `colour` (within tol per channel), without edge blends: where two flat colours meet the capture holds
    one-pixel lines of in-between values (half of 102 is 51, another object's colour), so a pixel counts only if at least 4 of the 9
    pixels around it, itself included, are in the colour too. An object's own pixels pass (a 3 x 3 patch or wider); a line does not."""
    near = np.all(np.abs(ids.astype(np.int16) - np.array(colour, dtype=np.int16)) <= tol, axis=-1)
    padded = np.pad(near, 1).astype(np.uint8)
    h, w = near.shape
    around = sum(padded[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3))
    return near & (around >= 4)


# --------------------------------------------------------------------------------------------------------------------
# Per object

def centroid(mask: np.ndarray):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return float(xs.mean()), float(ys.mean())


def compare_masks(target_mask: np.ndarray, game_mask: np.ndarray) -> dict:
    """Centre offset (game minus target) as a share of frame width and height, and intersection over union."""
    h, w = target_mask.shape
    inter = int(np.count_nonzero(target_mask & game_mask))
    union = int(np.count_nonzero(target_mask | game_mask))
    tc, gc = centroid(target_mask), centroid(game_mask)
    if tc is None or gc is None:
        return {"dx": None, "dy": None, "offset": None, "iou": 0.0 if union else None,
                "target_px": int(target_mask.sum()), "game_px": int(game_mask.sum())}
    dx, dy = (gc[0] - tc[0]) / w, (gc[1] - tc[1]) / h
    return {"dx": dx, "dy": dy, "offset": max(abs(dx), abs(dy)), "iou": inter / union,
            "target_px": int(target_mask.sum()), "game_px": int(game_mask.sum())}


def tolerance_for(register: dict, tier: str) -> dict:
    merged = {**DEFAULT_TOLERANCE.get(tier, DEFAULT_TOLERANCE["mid"]), **register.get("tolerance", {}).get(tier, {})}
    return {"offset": float(merged["offset"]), "iou": float(merged["iou"])}


def check_register(register: dict) -> list[dict]:
    objects = register.get("objects")
    if not isinstance(objects, list) or not objects:
        raise ValueError("register has no objects")
    seen = set()
    for o in objects:
        for key in ("id", "class", "tier", "outline"):
            if key not in o:
                raise ValueError(f"register object {o.get('id', '?')} lacks '{key}'")
        if o["id"] in seen:
            raise ValueError(f"register id '{o['id']}' appears twice")
        seen.add(o["id"])
        if o["tier"] not in TIERS:
            raise ValueError(f"register object {o['id']}: tier '{o['tier']}' is not one of {TIERS}")
        if len(o["outline"]) < 3:
            raise ValueError(f"register object {o['id']}: an outline needs 3 points or more")
    if len(objects) > 215:
        raise ValueError("a register holds at most 215 objects (id colours)")
    return objects


def percentiles(values: np.ndarray):
    if values.size == 0:
        return None
    return [float(v) for v in np.percentile(values, [5, 50, 95])]


def build_report(target: np.ndarray, game: np.ndarray, ids: np.ndarray, register: dict, scene_ids: dict | None = None) -> dict:
    """The whole measurement as plain data. All three images must be the same size (the caller resizes the target)."""
    objects = check_register(register)
    h, w = game.shape[:2]
    frame = tuple(register.get("frame", (w, h)))
    colours = {o["id"]: tuple(scene_ids[o["id"]]) if scene_ids and o["id"] in scene_ids else id_colour(i + 1)
               for i, o in enumerate(objects)}
    in_scene = {o["id"]: (scene_ids is None or o["id"] in scene_ids) for o in objects}

    per_object, target_tier, game_tier = [], np.full((h, w), -1, np.int8), np.full((h, w), -1, np.int8)
    target_masks, game_masks = {}, {}
    for o in objects:
        t = rasterise(o["outline"], frame, (w, h))
        g = id_mask(ids, colours[o["id"]]) if in_scene[o["id"]] else np.zeros((h, w), bool)
        target_masks[o["id"]], game_masks[o["id"]] = t, g
    # Tier maps: far first so nearer objects overwrite (the register's own order inside a tier).
    for tier_index in (2, 1, 0):
        for o in objects:
            if TIERS.index(o["tier"]) == tier_index:
                target_tier[target_masks[o["id"]]] = tier_index
                game_tier[game_masks[o["id"]]] = tier_index

    for o in objects:
        tol = tolerance_for(register, o["tier"])
        m = compare_masks(target_masks[o["id"]], game_masks[o["id"]])
        if not in_scene[o["id"]]:
            status = "not in scene"
        elif m["game_px"] < MIN_VISIBLE_PX:
            status = "not visible"
        elif m["offset"] is None:
            status = "off"      # the registered outline is wholly outside the frame: nothing to compare with
        else:
            offset_only = o["class"] in register.get("offset_only_classes", ())
            status = "ok" if (m["offset"] <= tol["offset"] and (offset_only or m["iou"] >= tol["iou"])) else "off"
        per_object.append({"id": o["id"], "class": o["class"], "tier": o["tier"], "tolerance": tol, "status": status,
                           "iou_gated": o["class"] not in register.get("offset_only_classes", ()), **m})

    present = [r for r in per_object if r["status"] in ("ok", "off")]
    def badness(r):
        if r["offset"] is None:     # an outline wholly off the frame: worse than any measured miss
            return float("inf")
        if not r["iou_gated"]:
            return r["offset"] / r["tolerance"]["offset"]
        return max(r["offset"] / r["tolerance"]["offset"], r["tolerance"]["iou"] / max(r["iou"], 1e-9))
    worst = sorted(present, key=badness, reverse=True)[:10]

    # Objects in the id capture that the register does not know: an extra scene id, or an unknown colour.
    registered = {o["id"] for o in objects}
    extra_scene = sorted(set(scene_ids) - registered) if scene_ids else []
    known = np.zeros((h, w), bool)
    for o in objects:
        known |= id_mask(ids, colours[o["id"]])
    for k in extra_scene:
        known |= id_mask(ids, scene_ids[k])
    unknown = np.any(ids > ID_TOLERANCE, axis=-1) & ~known
    unregistered = []
    if unknown.any():
        cols, counts = np.unique(ids[unknown].reshape(-1, 3), axis=0, return_counts=True)
        for c, n in sorted(zip(cols.tolist(), counts.tolist()), key=lambda cn: -cn[1])[:10]:
            if n / (h * w) < UNREGISTERED_MIN_SHARE:
                continue
            # Edge blends of two objects are lines of in-between colours: only a colour that holds regions of its own counts.
            solid = int(id_mask(ids, c, tol=0).sum())
            if solid / (h * w) >= UNREGISTERED_MIN_SHARE:
                unregistered.append({"colour": c, "share": solid / (h * w)})

    # Bands: brightness and land-use coverage per depth tier.
    lum_t, lum_g = luminance(target), luminance(game)
    gate_pp = float(register.get("coverage_gate_pp", COVERAGE_GATE_PP))
    classes = sorted({o["class"] for o in objects})
    bands = {}
    for ti, tier in enumerate(TIERS):
        tmask, gmask = target_tier == ti, game_tier == ti
        coverage = {}
        for cls in classes:
            tc = np.zeros((h, w), bool)
            gc = np.zeros((h, w), bool)
            for o in objects:
                if o["class"] == cls and o["tier"] == tier:
                    tc |= target_masks[o["id"]]
                    gc |= game_masks[o["id"]]
            if tc.any() or gc.any():
                a, b = 100.0 * tc.mean(), 100.0 * gc.mean()
                coverage[cls] = {"target_pct": float(a), "game_pct": float(b), "diff_pp": b - a, "ok": bool(abs(b - a) <= gate_pp)}
        bands[tier] = {"target_share_pct": 100.0 * tmask.mean(), "game_share_pct": 100.0 * gmask.mean(),
                       "target_brightness_p5_p50_p95": percentiles(lum_t[tmask]),
                       "game_brightness_p5_p50_p95": percentiles(lum_g[gmask]), "coverage": coverage}

    mismatches = [r["id"] for r in per_object if r["status"] in ("not in scene", "not visible")]
    off = [r["id"] for r in per_object if r["status"] == "off"]
    coverage_fail = [f"{t}/{c}" for t, b in bands.items() for c, v in b["coverage"].items() if not v["ok"]]
    gate = not (mismatches or off or extra_scene or unregistered or coverage_fail)
    return {"size": [w, h], "objects": per_object, "worst": [r["id"] for r in worst], "not_in_scene": [r["id"] for r in per_object if r["status"] == "not in scene"],
            "not_visible": [r["id"] for r in per_object if r["status"] == "not visible"], "extra_in_scene": extra_scene,
            "unregistered_colours": unregistered, "bands": bands, "coverage_failures": coverage_fail, "off": off, "gate_pass": gate}


# --------------------------------------------------------------------------------------------------------------------
# Pictures and text

def blur_pair_sheet(target: np.ndarray, game: np.ndarray, panel_width: int = 640) -> Image.Image:
    """Rows: colour, greyscale, greyscale blurred at sigma 8 and 24 px (at 1920 wide; scaled to the frame); columns target | game."""
    h, w = game.shape[:2]
    scale = w / 1920.0
    rows = [("colour", None), ("grey", 0.0)] + [(f"grey blur {s:g} px", s * scale) for s in SIGMAS_1920]
    ph = round(panel_width * h / w)
    sheet = Image.new("RGB", (2 * panel_width, len(rows) * (ph + 14)), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for r, (label, sigma) in enumerate(rows):
        for c, (name, img) in enumerate((("target", target), ("game", game))):
            if sigma is None:
                tile = img
            else:
                lum = luminance(img)
                if sigma > 0:
                    lum = gaussian_blur(lum, sigma)
                grey = linear_to_srgb8(lum)
                tile = np.stack([grey] * 3, axis=-1)
            panel = Image.fromarray(tile).resize((panel_width, ph), Image.LANCZOS)
            top = r * (ph + 14)
            sheet.paste(panel, (c * panel_width, top + 14))
            draw.text((c * panel_width + 4, top + 1), f"{name}: {label}", fill=(230, 230, 230))
    return sheet


def outlines_image(game: np.ndarray, register: dict, report: dict) -> Image.Image:
    h, w = game.shape[:2]
    frame = tuple(register.get("frame", (w, h)))
    img = Image.fromarray(game).convert("RGB")
    draw = ImageDraw.Draw(img)
    sx, sy = w / frame[0], h / frame[1]
    status = {r["id"]: r["status"] for r in report["objects"]}
    for o in register["objects"]:
        pts = [(x * sx, y * sy) for x, y in o["outline"]]
        colour = (60, 220, 60) if status[o["id"]] == "ok" else (240, 50, 50)
        draw.line(pts + [pts[0]], fill=colour, width=max(1, round(w / 960)))
        draw.text((pts[0][0] + 3, pts[0][1] + 2), o["id"], fill=colour)
    return img


def overlay_image(target: np.ndarray, game: np.ndarray, alpha: float = 0.5) -> np.ndarray:
    """The target over the capture at `alpha` opacity (the match camera's check, `overlay.png`)."""
    t = resize_rgb(target, (game.shape[1], game.shape[0]))
    return np.round(alpha * t.astype(np.float64) + (1 - alpha) * game.astype(np.float64)).astype(np.uint8)


def format_report(rep: dict) -> str:
    out = [f"match report: frame {rep['size'][0]} x {rep['size'][1]}, {len(rep['objects'])} registered objects, "
           f"gate {'PASS' if rep['gate_pass'] else 'FAIL'}", ""]
    out.append(f"{'id':<22}{'tier':<6}{'dx %':>8}{'dy %':>8}{'max %':>8}{'iou':>7}  status  (iou in brackets: reported, not gated)")
    for r in rep["objects"]:
        if r["offset"] is None or r["status"] not in ("ok", "off"):
            out.append(f"{r['id']:<22}{r['tier']:<6}{'-':>8}{'-':>8}{'-':>8}{'-':>7}  {r['status']}")
        else:
            iou = f"{r['iou']:.2f}" if r["iou_gated"] else f"({r['iou']:.2f})"
            out.append(f"{r['id']:<22}{r['tier']:<6}{100 * r['dx']:>8.2f}{100 * r['dy']:>8.2f}{100 * r['offset']:>8.2f}{iou:>7}  {r['status']}")
    out += ["", "worst ten: " + (", ".join(rep["worst"]) or "none")]
    out.append("in the register, not in the scene: " + (", ".join(rep["not_in_scene"]) or "none"))
    out.append("in the scene, not visible from the camera: " + (", ".join(rep["not_visible"]) or "none"))
    out.append("in the scene, not in the register: " + (", ".join(rep["extra_in_scene"]) or "none"))
    out.append("unregistered colours in the id capture: " + (", ".join(f"{u['colour']} ({100 * u['share']:.2f}%)" for u in rep["unregistered_colours"]) or "none"))
    return "\n".join(out) + "\n"


def format_bands(rep: dict) -> str:
    out = ["bands: brightness is linear luminance (0..1) of the pixels inside each tier's registered objects; "
           "coverage is the share of the whole frame", ""]
    for tier, b in rep["bands"].items():
        def fmt(v):
            return "no pixels" if v is None else "p5 %.4f  p50 %.4f  p95 %.4f" % tuple(v)
        out.append(f"{tier}: area target {b['target_share_pct']:.1f}% game {b['game_share_pct']:.1f}%")
        out.append(f"  target {fmt(b['target_brightness_p5_p50_p95'])}")
        out.append(f"  game   {fmt(b['game_brightness_p5_p50_p95'])}")
        for cls, v in b["coverage"].items():
            out.append(f"  {cls:<14} target {v['target_pct']:5.1f}%  game {v['game_pct']:5.1f}%  diff {v['diff_pp']:+6.1f} pp  {'ok' if v['ok'] else 'FAIL'}")
    return "\n".join(out) + "\n"


def run_report(args) -> int:
    game = load_rgb(args.game)
    size = (game.shape[1], game.shape[0])
    target = resize_rgb(load_rgb(args.target), size)
    ids = resize_rgb(load_rgb(args.ids), size, nearest=True)
    register = json.loads(pathlib.Path(args.register).read_text(encoding="utf-8"))
    scene_ids = json.loads(pathlib.Path(args.scene_ids).read_text(encoding="utf-8")) if args.scene_ids else None
    rep = build_report(target, game, ids, register, scene_ids)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    blur_pair_sheet(target, game).save(out / "blur_pair.png")
    outlines_image(game, register, rep).save(out / "outlines.png")
    Image.fromarray(target).save(out / "pair_target.png")
    Image.fromarray(game).save(out / "pair_game.png")
    (out / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    text = format_report(rep)
    (out / "report.txt").write_text(text, encoding="utf-8")
    (out / "bands.txt").write_text(format_bands(rep), encoding="utf-8")
    print(text, end="")
    return 0 if (rep["gate_pass"] or args.no_fail) else 1


def run_overlay(args) -> int:
    game = load_rgb(args.game)
    Image.fromarray(overlay_image(load_rgb(args.target), game, args.alpha)).save(args.out)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report", help="measure a game capture against the target")
    for name in ("target", "game", "ids", "register", "out"):
        r.add_argument(f"--{name}", required=True)
    r.add_argument("--scene-ids")
    r.add_argument("--no-fail", action="store_true", help="exit 0 even when a gate fails")
    r.set_defaults(fn=run_report)
    o = sub.add_parser("overlay", help="the target at 50%% opacity over the capture")
    for name in ("target", "game", "out"):
        o.add_argument(f"--{name}", required=True)
    o.add_argument("--alpha", type=float, default=0.5)
    o.set_defaults(fn=run_overlay)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
