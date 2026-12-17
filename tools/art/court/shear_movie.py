"""Combine only matched camera passes and report smoke over the falling pieces."""

import json
from pathlib import Path
import sys

import numpy as np

from aftermath_clock import START, END, LANDINGS
from aftermath_compose import viewpoint, splice, check_depth, balance, encode, stills
from vale_take_view import Film, read
from shear_clock import REGION
from shear_air import CUES
from shear_kit import check
from shear_draw import draw


class Take(Film):
    def __init__(self, root, h):
        from slate_encode import feather
        from grit_kit import tiles

        check(root)
        super().__init__(root.parent, root.parent / "ValeTake" / f"view{h}", h)
        self.motion = root / f"moving{h}"
        view = viewpoint(self.motion, "pose", h, "street")
        for attr in ("eye", "right", "up", "back", "sun", "points"):
            if not np.array_equal(getattr(view, attr), getattr(self.view, attr)):
                raise ValueError("Camera mismatch")
        self.region = REGION[h]
        self.edge = feather(*self.region)
        self.clouds = {cue: tiles(root / "Kit", cue, h == 150) for cue in CUES}
        self.report = []

    def plate(self, frame, name=None):
        rgb, z = super().plate(frame, name)
        x, y, w, h = self.region
        box = np.s_[y : y + h, x : x + w]
        patch = read(self.motion, f"{frame:04}", (w, h))
        check_depth(frame, z[box], patch[1], self.edge[..., 0])
        # New visible geometry below the upper body in the same locked
        # take. Excludes the exposed street, camera and upper trim.
        world_z = self.view.eye[2] + self.view.rays[box][..., 2] * patch[1]
        self.falling = (box, (z[box] - patch[1] > 0.03) & (world_z < 13.05))
        return splice((rgb, z), patch, self.region, self.edge)

    def cook(self, frame, name=None):
        base = super().cook(frame, name)
        rgb, through, area = draw(self.view, base, self.clouds, frame)
        box, mask = self.falling
        self.report.append(
            dict(
                frame=frame,
                plane_pixels=area,
                cloud_pixels=int((through < 0.955).sum()),
                foreground_pixels=int(mask.sum()),
                mean_transmission=round(float(through[box][mask].mean()), 5)
                if mask.any()
                else None,
            )
        )
        return rgb

    def frames(self):
        for frame in range(START, END):
            if frame % 12 == 0:
                print(self.view.height, frame, flush=True)
            yield balance(self.cook(frame)).tobytes()


def measures(rows):
    if [row["frame"] for row in rows] != list(range(START, END)):
        raise ValueError("Incomplete coverage")
    landing = [row for row in rows if row["frame"] in LANDINGS]
    if any(not row["foreground_pixels"] or not row["cloud_pixels"] for row in landing):
        raise ValueError("Missing contact")
    return dict(
        peak_plane_pixels=max(r["plane_pixels"] for r in rows),
        peak_cloud_pixels=max(r["cloud_pixels"] for r in rows),
        landing=landing,
    )


if __name__ == "__main__":
    mode, base, support, height, ff = sys.argv[1:]
    sys.path.append(str(Path(support).resolve(strict=True)))
    root = Path(base).resolve(strict=True)
    (root / "light").mkdir(exist_ok=True)
    h = int(height)
    if h not in REGION:
        raise ValueError(height)
    if mode == "stills":
        stills(root, h, revision=True)
    elif mode == "clip":
        source = Take(root, h)
        encode(
            root, h, Path(ff).resolve(strict=True), source, root.parent / "Aftermath"
        )
        print(measures(source.report))
        (root / f"coverage{h}.json").write_text(
            json.dumps(source.report, indent=2), encoding="utf8"
        )
    else:
        raise ValueError(mode)
