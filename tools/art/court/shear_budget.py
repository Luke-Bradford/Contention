"""Estimate a four-plane alternative against matched close and distant frames."""

import json
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from aftermath_compose import viewpoint, Revised
from aftermath_clock import LEAD_XYZ, LANDINGS
from shear_air import CUES, N
from shear_draw import draw, sources
from shear_kit import check, MANIFEST
from shear_movie import Film, Take

HERE = Path(__file__).resolve().parent
PIN = HERE / "shear_budget.json"


def burst():
    return [
        (CUES[(i + j) % 2], np.array(LEAD_XYZ) + [(i - 2.5) * 6, (j - 2) * 6, 0])
        for j in range(5)
        for i in range(6)
    ]


def packed(bounds):
    if set(bounds) != set(CUES):
        raise ValueError("Unknown cue")
    a = np.asarray([bounds[k] for k in CUES])
    if a.shape != (2, N, 16) or a.dtype.kind not in "iu" or a.min() < 0 or a.max() > 63:
        raise ValueError("Wrong extents")
    rect = a.reshape(-1, 4)
    used = rect[rect.any(axis=1)]
    if np.any(used[:, :2] <= 0) or np.any(used[:, :2] >= used[:, 2:]):
        raise ValueError("Inverted or clipped extent")
    return a.astype("u1").tobytes()


def estimate(root):
    from grit_kit import tiles
    from dust_budget import support, project, camera_spec, verify_projection

    check(root, True)
    sheets = {cue: tiles(root / "Kit", cue, True) for cue in CUES}
    bounds = {cue: [support(tile) for tile in a] for cue, a in sheets.items()}
    pins = json.loads(MANIFEST.read_bytes())["sha256"]
    poses = {}
    areas = {}
    for h in (40, 150):
        view = viewpoint(root / f"moving{h}", "pose", h, "street")
        poses[str(h)] = camera_spec(view)
        # Exercise both directions at the actual hero origins, also at
        # the four extreme positions of the artificial crowd.
        centres = {key: p for key, age, p, _ in sources(86) if age in (8, 4)}
        for key in CUES:
            for p in [
                centres[key],
                *(
                    point
                    for _, point in burst()
                    if abs(point[0] - LEAD_XYZ[0]) > 14.9
                    and abs(point[1] - LEAD_XYZ[1]) > 11.9
                ),
            ]:
                for tile, row in zip(sheets[key], bounds[key], strict=True):
                    verify_projection(tile, row, view.eye - p)
        areas[str(h)] = {
            "thirty": project(view, bounds, burst()),
            **{key: project(view, bounds, [(key, centres[key])]) for key in CUES},
        }
        print(h, areas[str(h)], flush=True)
    return dict(
        presentation_only=True,
        source_sha256={key: pins[key + "_far.png"] for key in CUES},
        order=list(CUES),
        u8_sha256=sha256(packed(bounds)).hexdigest(),
        camera=poses,
        area=areas,
        boxes=bounds,
    )


def comparison(root, h):
    from grit_kit import tiles

    take = Take(root, h)
    earlier = Revised(root.parent / "Aftermath", h)
    coarse = {cue: tiles(root / "Kit", cue, True) for cue in CUES}
    results = []
    for f in (82, 86, 90, *sorted(LANDINGS), 102, 108):
        clean = Film.cook(take, f)
        a, through, n = draw(take.view, clean, take.clouds, f)
        b, alt, m = draw(take.view, clean, coarse, f, single=True)
        cloud = (through < 0.955) | (alt < 0.955)
        box, mask = take.falling
        if not cloud.any() or not 0 < m < n:
            raise ValueError("Check projected bounds")
        error = abs(a[cloud].astype("f") - b[cloud]).mean(axis=1)
        report = dict(
            frame=f,
            reference_pixels=n,
            reduced_pixels=m,
            affected=int(cloud.sum()),
            mean_rgb_error=round(float(error.mean()), 3),
            p95_rgb_error=round(float(np.percentile(error, 95)), 3),
        )
        if f in LANDINGS:
            if not mask.any():
                raise ValueError("Missing falling parts")
            report["transmission"] = [
                round(float(v[box][mask].mean()), 4) for v in (through, alt)
            ]
            # Restrict to the same surfaces in the preceding shot. Colour
            # distance to this cut before adding its two clouds is a proxy,
            # including changes in lighting and sampling between renders.
            control = earlier.cook(f)
            same = mask & (abs(earlier.view.depth[box] - take.view.depth[box]) < 0.01)
            if same.sum() < 0.95 * mask.sum():
                raise ValueError("Different foreground at landing")
            baseline = clean[box][same].astype("f")
            report["matched_pixels"] = int(same.sum())
            report["rgb_distance_to_clear"] = [
                round(float(abs(im[box][same] - baseline).mean()), 3)
                for im in (control, a, b)
            ]
        results.append(report)
        print(h, report, flush=True)
    return results


if __name__ == "__main__":
    mode, path, street = sys.argv[1:]
    sys.path.append(str(Path(street).resolve(strict=True)))
    root = Path(path).resolve(strict=True)
    if mode in ("estimate", "verify"):
        data = estimate(root)
        if mode == "verify":
            if data != json.loads(PIN.read_bytes()):
                raise ValueError("Changed screen coverage")
        else:
            (root / PIN.name).write_text(json.dumps(data, indent=2), encoding="utf8")
    elif mode in ("40", "150"):
        check(root, True)
        rows = comparison(root, int(mode))
        (root / f"planes{mode}.json").write_text(
            json.dumps(rows, indent=2), encoding="utf8"
        )
    else:
        raise ValueError(mode)
