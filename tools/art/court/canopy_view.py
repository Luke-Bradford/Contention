"""Quantify visible differences after replacing the staged geometry in Vale."""

import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canopy_record import STATES, verify, digest, RECORD
from cooling_clock import REGIONS
from vale_take_view import camera, read


def compare(ref, actual):
    mask, z, colour = ref
    new, z2, colour2 = actual
    if (
        z.shape != mask.shape
        or z2.shape != mask.shape
        or new.shape != mask.shape
        or colour.shape != (*z.shape, 3)
        or colour2.shape != colour.shape
    ):
        raise ValueError("Different plate sizes")
    if not all(np.isfinite(a).all() for a in (z, z2, colour, colour2)):
        raise ValueError("Bad plate data")
    union = mask | new
    if not (mask.any() and new.any()):
        raise ValueError("Missing cover")
    score = np.count_nonzero(mask & new) / np.count_nonzero(union)
    depth = np.mean(np.abs(z - z2)[union] < 0.10)
    delta = np.abs(colour.astype(float) - colour2)[union].mean()
    return dict(
        original=int(mask.sum()),
        imported=int(new.sum()),
        overlap=round(float(score), 4),
        within_10cm=round(float(depth), 4),
        mean_channel_delta=round(float(delta), 3),
    )


def load(folder, h, pose, step):
    x, y, w, d = REGIONS[h]
    rgb, z = read(folder, f"{step:02}", (w, d))
    eye, axes, _ = camera(pose, h)
    focal = pose["lens"] * 1280 / 36
    j, i = np.mgrid[y : y + d, x : x + w]
    ray = (
        np.stack(
            [(i + 0.5 - 640) / focal, (360 - j - 0.5) / focal, -np.ones_like(z)],
            axis=-1,
        )
        @ axes.T
    )
    loader = np.linalg.inv(np.array(pose["loader"]))
    local = (eye + ray * z[..., None]) @ loader[:3, :3].T + loader[:3, 3]
    a, b, c = np.moveaxis(local, -1, 0)
    # Top of the bed above the rails. Lower running gear and cab excluded.
    mask = (a >= -4.1) & (a < 0.79) & (abs(b) < 1.4) & (c > 2.26) & (c < 3.39)
    return mask, z, rgb


def measure(proof, ref, h):
    pose = json.loads((ref / "pose.json").read_bytes())
    if pose != json.loads((proof / "pose.json").read_bytes()):
        raise ValueError("Mismatched camera, truck or lighting")
    report = {}
    for state, step in STATES.items():
        report[state] = compare(load(ref, h, pose, step), load(proof, h, pose, step))
    return report


def accept(report, h):
    if set(report) != set(STATES) or h not in REGIONS:
        raise ValueError("Missing comparison")
    limit = 0.975 if h == 40 else 0.88
    previous = None
    for state in STATES:
        row = report[state]
        if not (
            limit <= row["overlap"] <= 1
            and limit <= row["within_10cm"] <= 1
            and 0 <= row["mean_channel_delta"] < 15
        ):
            raise ValueError("Check cover shape, position or finish " + state)
        area = row["imported"]
        if (
            type(area) is not int
            or area < 100
            or area > REGIONS[h][2] * REGIONS[h][3]
            or (previous is not None and area >= previous * 0.85)
        ):
            raise ValueError("No distinct loss of cover at " + state)
        previous = area


def sources(root):
    if root.parent.name != "Organic":
        raise ValueError(
            "Use a study folder under Saved/Court/Organic, such as Canopy or CanopyCandidate"
        )
    yard = root.parent.parent / "Field/Motorpool/Yard/adc_logistics.blend"
    cooling = root.parent / "Cooling"
    if not yard.is_file():
        raise ValueError(f"Missing Motorpool source at {yard}")
    for h in REGIONS:
        if not (cooling / f"truck{h}" / "pose.json").is_file():
            raise ValueError(f"Missing #993 {h} m view under {cooling}")
    return yard, cooling


def survey(root, kit):
    yard, cooling = sources(root)
    selection = verify(root / kit)
    if selection["source"] != digest(yard):
        raise ValueError("Truck changed")
    results = {}
    for h in REGIONS:
        source = cooling / f"truck{h}"
        check = root / f"check{h}"
        report = measure(check, source, h)
        print(h, report)
        accept(report, h)
        results[str(h)] = report
    return dict(states=STATES, mesh_pins=digest(root / kit / RECORD), cameras=results)


if __name__ == "__main__":
    mode, arg = sys.argv[1:]
    if mode not in ("candidate", "verify"):
        raise ValueError(mode)
    root = Path(arg).resolve(strict=True)
    results = survey(root, "Kit" if mode == "verify" else "Proof")
    if mode == "candidate":
        (root / "measured.json").write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf8"
        )
    elif results != json.loads(
        Path(__file__).with_name("canopy_views.json").read_bytes()
    ):
        raise ValueError("Changed camera measurements")
