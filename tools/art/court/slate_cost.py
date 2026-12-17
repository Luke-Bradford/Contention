"""Count visible pixel centres on the two animated groups against the house alone."""

from itertools import product
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slate_verify import check, HERE
from slate_film import load_drop
from street_verify import PARENT


def views(rec, batches, degrees):
    # Identical projection to the two locked 1920 by 1080 films.
    eye = np.array(rec["eye"]) - [481.666667, 577, 11.8109]
    right, up, back = np.asarray(rec["matrix"])[:3, :3].T
    if degrees:
        # Sensitivity to azimuth only. Keep the house and surface heights fixed.
        t = np.radians(degrees)
        c, s = np.cos(t), np.sin(t)
        turn = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        eye = turn @ eye
        right, up, back = (turn @ v for v in (right, up, back))
    focal = rec["lens"] * 1920 / 36
    bounds = []
    for b in batches:
        lo, hi = b["mesh"]["motion_bounds"]
        for point in product(*zip(lo, hi, strict=True)):
            v = point - eye
            forward = -v @ back
            if not np.isfinite(forward) or forward <= 0:
                raise ValueError("Fall outside the forward view")
            s = focal / forward
            bounds.append((960 + s * (v @ right), 540 - s * (v @ up)))
    x0, y0 = np.floor(np.min(bounds, axis=0)).astype(int) - 2
    x1, y1 = np.ceil(np.max(bounds, axis=0)).astype(int) + 2
    if not (0 <= x0 < x1 <= 1920 and 0 <= y0 < y1 <= 1080):
        raise ValueError("Clipped fall")
    y, x = np.mgrid[y0:y1, x0:x1]
    rays = (
        (x[..., None] + 0.5 - 960) * right
        + (540 - y[..., None] - 0.5) * up
        - focal * back
    )
    rays = rays.reshape(-1, 3)
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    return Vector(eye), [Vector(row) for row in rays]


def depth(ob, eye, rays):
    m = ob.data
    m.calc_loop_triangles()
    tree = BVHTree.FromPolygons(
        [v.co[:] for v in m.vertices],
        [f.vertices[:] for f in m.loop_triangles],
        all_triangles=True,
    )

    def cast(ray):
        d = tree.ray_cast(eye, ray)[3]
        return d if d is not None else np.inf

    return np.fromiter(map(cast, rays), float, count=len(rays))


def cost(root, h, motion, degrees=0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rec = json.loads((root / f"movie{h}" / "pose.json").read_bytes())
    if rec["height"] != h or rec["width"] != 1920:
        raise ValueError("Wrong camera")
    batches = motion["batches"]
    eye, rays = views(rec, batches, degrees)
    result = []
    settled = None
    for name, b in zip(["Split", "Exposed"], batches, strict=True):
        path = (
            root / "Kit" / (PARENT + "_" + name + ("_Far" if h == 150 else "") + ".fbx")
        )
        bpy.ops.wm.fbx_import(
            filepath=str(path), import_colors="LINEAR", use_anim=False
        )
        (shell,) = bpy.context.selected_objects
        house = depth(shell, eye, rays)
        mask = house if settled is None else np.minimum(house, settled)
        obj, move = load_drop(root / "Fall", b)
        counts = []
        for i in range(motion["samples"] - 1 if degrees else 0, motion["samples"]):
            move(i)
            z = depth(obj, eye, rays)
            counts.append(int(np.sum(z < mask)))
        if not degrees and (not max(counts) or counts[-1] != counts[-2]):
            raise ValueError("Invisible or unsettled debris")
        settled = z if settled is None else np.minimum(z, settled)
        record = dict(
            state=name,
            active_group_px=counts,
            all_settled_px=int(np.sum(settled < house)),
        )
        if h == 150:
            rest = root / "Rest" / (PARENT + "_" + name + "Rest_Far.fbx")
            bpy.ops.wm.fbx_import(
                filepath=str(rest), import_colors="LINEAR", use_anim=False
            )
            (proxy,) = bpy.context.selected_objects
            reduced = depth(proxy, eye, rays)
            seen, kept = settled < house, reduced < house
            common = seen & kept
            if not degrees and not common.any():
                raise ValueError("No shared settled pixels")
            record["rest"] = dict(
                matched_px=int(common.sum()),
                lost_px=int(np.sum(seen & ~kept)),
                added_px=int(np.sum(kept & ~seen)),
                median_depth_delta_m=round(
                    float(np.median(np.abs(settled[common] - reduced[common]))), 5
                )
                if common.any()
                else None,
            )
            print(name, record["rest"], flush=True)
        result.append(record)
        print(h, name, max(counts), counts[-1], record["all_settled_px"], flush=True)
    return result


if __name__ == "__main__":
    (folder,) = sys.argv[sys.argv.index("--") + 1 :]
    root = Path(folder).resolve(strict=True)
    check(root)
    motion = json.loads((HERE / "slate_motion.json").read_bytes())
    report = {str(h): cost(root, h, motion) for h in (40, 150)}
    report["far_rotations_deg"] = {
        str(a): [s["rest"] for s in cost(root, 150, motion, a)]
        for a in range(45, 360, 45)
    }
    (root / "slate_cost.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )
