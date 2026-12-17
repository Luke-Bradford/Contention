"""One late, burnt-out state of the damaged Vale hauler, local metres."""

from pathlib import Path
import json
import os
import sys

import numpy as np

from canopy_record import digest, UNIT, names, verify as cover_check

OLD = "SM_adc_logistics_burnt"
BASE = "SM_adc_logistics_cinders"
CAB = "SM_adc_logistics_cab_crushed"
LEVELS = {40: ("", 0.048), 150: ("_far", 0.108)}
SLOT = "BurntSteel"
MANIFEST = "cinder_truck.json"
RECORD = Path(__file__).with_name(MANIFEST)
INPUTS = {
    "old_mesh": "36c17144844d818634485a390030ef80115868766ba84235ac69aa1f94e76a7c",
    "old_info": "065a767450d08de153514630d83be3dd55badc3f4bea471632e6a36c11778c79",
    "crushed": "9c50ab1d75836b55fd1431bd3f8a1dbc5396f5a43e84c253512c6f5aacdf965c",
    "spent": "706a99a4171e34ce0ec546e5aa2f4c46eed00517688faa5dc7a6d4a8698fc99c",
    "wheels": "e27aef13a04d12f04b4c2bf8bdf5a106223f769803fa10eeec93d1455f13a858",
}


def sources(court):
    from bodywork_rules import validate

    old = court / "Combat/Import/Vehicles" / OLD
    cab = court / "Organic/Bodywork/Cab"
    cover = court / "Organic/Canopy/Kit"
    validate(cab)
    cover_check(cover)
    files = dict(
        old_mesh=old.with_suffix(".fbx"),
        old_info=old.with_suffix(".json"),
        crushed=cab / (CAB + ".fbx"),
        spent=cover / (names()["spent"] + ".fbx"),
        wheels=court / "Field/Motorpool/Yard/adc_logistics.blend",
    )
    for key, path in files.items():
        if digest(path) != INPUTS[key]:
            raise ValueError(f"Unselected {key} source")
    return files


def settle(xyz):
    """Bring the same frame, supports and bed down over the collapsed front tyres."""
    x, y, z = np.asarray(xyz, dtype=float).T
    if not np.isfinite(xyz).all() or np.min(z) < -0.0001:
        raise ValueError("Invalid truck position")
    nose = np.exp(-(((y + 2.86) * 0.45) ** 2))
    tilt = np.clip(0.51 - x * 0.34, 0, 1)
    sag = 0.072 + 0.048 * tilt + nose * (0.115 + 0.153 * tilt)
    # Smooth pinch near the road. No floating axle or uniform flattening of the cab.
    z = z - sag * (1 - np.exp(-np.maximum(0, z) * 2.14))
    top = np.clip((z - 1.99) * 0.79, 0, 1)
    dent = np.exp(-((x + 0.46) ** 2 * 2.0 + (y + 2.71) ** 2))
    return np.column_stack(
        [
            x - top * (0.16 * dent + 0.024 * np.cos(y * 6.1)),
            y + 0.025 * top * np.sin(5 * x + 3 * y),
            np.maximum(0, z - 0.34 * top * dent),
        ]
    )


def paint(xyz, kind):
    """Pale hot edges, dull soot under the rails and exposed rust on the lower body."""
    x, y, z = xyz.T
    scale = (
        0.5
        + 0.25 * np.sin(19 * x + 7.25 * y - 8 * z)
        + 0.25 * np.cos(11 * x - 22 * y + 19 * z)
    )
    hot = np.clip(0.69 - 0.14 * y + 0.2 * np.cos(3.17 * y + 1.76 * x) - 0.09 * x, 0, 1)
    dark = np.column_stack(
        [0.014 + 0.019 * scale, 0.013 + 0.014 * scale, 0.012 + 0.012 * scale]
    )
    oxide = np.array([0.132, 0.055, 0.024]) * (0.21 + scale[:, None] ** 2)
    ash = np.array([0.195, 0.172, 0.147]) * (0.31 + scale[:, None])
    if kind == "tyre":
        return dark * 0.53
    if kind == "hoops":
        return (ash * 0.69 + oxide * 0.31) * (0.45 + 0.55 * scale[:, None])
    ash_mix = np.clip((z - 2.2) * 1.12, 0, 1) * np.clip(
        (scale + hot - 1.17) * 1.23, 0, 1
    )
    steel = dark + oxide * (0.61 - 0.49 * hot[:, None])
    if kind == "body":
        scale2 = np.sin(7 * x + 3 * y + 5 * z) * np.sin(11 * y - 17 * x + 9 * z)
        oxidation = np.clip(0.33 + 0.67 * scale2 - 0.24 * hot, 0, 1)
        steel = steel * (0.88 + 0.26 * scale2[:, None]) + oxide * oxidation[:, None]
        ash_mix *= 0.76
    return steel * (1 - ash_mix[:, None]) + ash * ash_mix[:, None]


def stipple(body, length):
    """Split long roof edges for soot colour only, without changing the surface."""
    points, faces, _ = body
    _, unique = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
    faces = faces[np.sort(unique)]
    faces = faces[(np.diff(np.sort(faces, axis=1), axis=1) > 0).all(axis=1)]
    if not np.isfinite(length) or length < 0.1 or not np.isfinite(points).all():
        raise ValueError("Wreck paint scale")
    while True:
        corners = points[faces]
        edge = np.sum((corners - np.roll(corners, -1, axis=1)) ** 2, axis=2)
        keep = (
            (edge.max(axis=1) > length**2)
            & (corners[:, :, 2].max(axis=1) > 2.45)
            & (corners[:, :, 1].max(axis=1) < -0.75)
        )
        if not keep.any():
            return points, faces, paint(points, "body")
        order = (edge[keep].argmax(axis=1)[:, None] + [0, 1, 2]) % 3
        a, b, c = np.take_along_axis(faces[keep], order, axis=1).T
        pairs, idx = np.unique(
            np.sort(np.column_stack((a, b)), axis=1), axis=0, return_inverse=True
        )
        mid = idx.ravel() + len(points)
        points = np.vstack((points, points[pairs].mean(axis=1)))
        faces = np.vstack(
            (faces[~keep], np.column_stack((a, mid, c)), np.column_stack((mid, b, c)))
        )


def verify(folder):
    folder = Path(os.path.abspath(folder))
    if folder.is_symlink() or folder.resolve(strict=True) != folder:
        raise ValueError("Linked package")
    pins = json.loads(RECORD.read_bytes())
    manifest = folder / MANIFEST
    if manifest.is_symlink() or pins != json.loads(manifest.read_bytes()):
        raise ValueError("Unselected wreck pair")
    validate(pins)
    expected = {MANIFEST}
    points = None
    for h, (suffix, _) in LEVELS.items():
        row = pins["levels"][str(h)]
        name = BASE + suffix
        mesh = folder / (name + ".fbx")
        data = folder / (name + ".json")
        expected.update([mesh.name, data.name])
        if (
            mesh.is_symlink()
            or data.is_symlink()
            or digest(mesh) != row["sha256"]
            or digest(data) != row["sidecar"]
        ):
            raise ValueError("Wrong FBX or sidecar")
        item = json.loads(data.read_bytes())
        if any(
            item[k] != v
            for k, v in dict(
                name=name,
                sha256=row["sha256"],
                triangles=row["triangles"],
                unit=UNIT,
                front="-Y",
                units="metres",
                state="burnt",
                slots=[SLOT],
            ).items()
        ):
            raise ValueError("Wreck metadata")
        check_origins(item["attach_m"], item["bounds"])
        if points is not None and points != item["attach_m"]:
            raise ValueError("Attachment drift")
        points = item["attach_m"]
    if {p.name for p in folder.iterdir()} != expected:
        raise ValueError("Wrong file set")
    return pins


def check_origins(points, bounds):
    if set(points) != {"fire", "smoke", "hatches"}:
        raise ValueError("Wreck origins")
    xyz = np.array([points["fire"], points["smoke"], *points["hatches"]], dtype=float)
    lo, hi = np.asarray(bounds)
    if (
        xyz.shape != (5, 3)
        or not np.isfinite(xyz).all()
        or (xyz < lo).any()
        or (xyz > hi).any()
        or len(np.unique(xyz, axis=0)) != 5
    ):
        raise ValueError("Wreck origins")


def validate(doc):
    if (
        doc["sources"] != INPUTS
        or doc["presentation_only"] is not True
        or doc["unit"] != UNIT
        or doc["width_px"] != 1920
        or doc["full_triangles"] != 105293
        or set(doc["levels"]) != {"40", "150"}
    ):
        raise ValueError("Wrong source or cameras")
    for h, (suffix, _) in LEVELS.items():
        row = doc["levels"][str(h)]
        if (
            row["name"] != BASE + suffix
            or type(row["triangles"]) is not int
            or not 0 < row["triangles"] <= (30000 if h == 40 else 12000)
            or row["door_rays_clear"] != 24
            or row["old_door_rays_clear"] != 0
            or len(row["gaps_m"]) != 5
            or not all(0 <= x < 0.055 for x in row["gaps_m"])
            or set(row["views"]) != {str(a) for a in range(0, 360, 45)}
        ):
            raise ValueError("Wreck checks")
        for m in row["views"].values():
            if (
                not 0 < m["shared_px"] <= m["union_px"]
                or not (0.99 if h == 40 else 0.97) <= m["iou"] <= 1
                or m["iou"] != round(m["shared_px"] / m["union_px"], 5)
                or not 0 <= m["depth_p95_m"] <= (0.10 if h == 40 else 0.31)
            ):
                raise ValueError("Wreck shape")


if __name__ == "__main__":
    for camera, spec in verify(Path(sys.argv[1]))["levels"].items():
        print(camera, spec["name"], spec["triangles"], "triangles")
