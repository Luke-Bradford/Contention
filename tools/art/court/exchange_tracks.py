"""Derive the art motion and foley cue sheet from the actual released cab FBXs.

Absolute transforms here are local to the original, stationary assembly.
Never drive the match, visibility or damage decisions from this offline take.
"""

import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bodywork_bake import encode  # noqa: E402
from bodywork_rules import FPS, HIT, validate  # noqa: E402
from bodywork_stage import BASE, BEATS  # noqa: E402
from exchange_timing import (
    CONTACTS,
    COUNT,
    FIRST,
    FLIGHTS,
    MISS,
    SOURCE,
    TAKES,
    frame,
    path,
    release,
)  # noqa: E402
from court_fbx import save_json  # noqa: E402


def contacts(folder, motion):
    """Pick the first frame within 12 mm of the rest plane after each separation."""
    specs = json.loads((folder / "bodywork.json").read_bytes())["parts"]
    result = {}
    for name, rows in motion.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        model = folder / (specs[name]["mesh"] + ".fbx")
        bpy.ops.wm.fbx_import(
            filepath=str(model), import_colors="LINEAR", use_anim=False
        )
        (ob,) = bpy.context.scene.objects
        heights = []
        for x, y, z, qx, qy, qz, qw in rows:
            vertical = Quaternion((qw, qx, qy, qz)).to_matrix()[2]
            heights.append(z + min(vertical.dot(v.co) for v in ob.data.vertices))
        touch = next(i for i, h in enumerate(heights, 1) if i > HIT[name] and h < 0.012)
        if min(heights) < -0.001 or heights[-1] > 0.012:
            raise ValueError("Ground contact " + name)
        result[name] = touch - FIRST
    return result


def timeline(motion, landings, moving):
    active = [k for k in motion if k != "door" or not moving]
    tracks = {k: [] for k in active}
    body = []
    for i in range(COUNT):
        f = frame(i)
        x, y, z, yaw, pitch = path(f, moving)
        parent = (
            Matrix.Translation((x, y, z))
            @ Matrix.Rotation(yaw, 4, "Z")
            @ Matrix.Rotation(pitch, 4, "Y")
        )
        body.append(encode(parent))
        for name in active:
            if f < HIT[name]:
                continue
            row = motion[name][min(f, len(motion[name])) - 1].copy()
            # Export axes in the original cab are forward -Y.
            row[1] = round(row[1] - release(f, HIT[name], moving), 6)
            tracks[name].append(row)
    pulses = []
    for i, (hit, lag) in enumerate(zip(CONTACTS, FLIGHTS, strict=True)):
        if hit != BEATS[i][0]:
            raise ValueError("Inconsistent visual timing")
        missed = moving and hit == HIT["door"]
        p = (
            Vector(MISS)
            if missed
            else Vector(BEATS[i][1]) + Vector((path(hit, moving)[0], 0, 0))
        )
        pulses.append(
            dict(
                departure=hit - lag - FIRST,
                contact=hit - FIRST,
                visible_on="road" if missed else "truck",
                map_m=list(BASE @ p),
            )
        )
    return dict(
        cues=pulses,
        body=body,
        pieces={
            k: dict(release=HIT[k] - FIRST, land=landings[k], poses=tracks[k])
            for k in active
        },
    )


def export(root):
    cab = root.parent / "Bodywork" / "Cab"
    validate(cab)
    motion = json.loads((cab / "motion.json").read_bytes())["poses"]
    landings = contacts(cab, motion)
    print("First ground frames", landings)
    folder = root / "Timing"
    folder.mkdir(parents=True, exist_ok=False)
    for take in TAKES:
        record = timeline(motion, landings, take == "moving")
        save_json(
            folder / (take + ".json"),
            dict(
                presentation_only=True,
                take=take,
                source_map_m=list(BASE @ Vector(SOURCE)),
                unit="adc_logistics",
                fps=FPS,
                first_frame=0,
                assembly_map_m=list(BASE.translation),
                **record,
            ),
        )


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
