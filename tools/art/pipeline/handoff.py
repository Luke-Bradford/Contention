"""Blender-free parts of the asset hand-off: argument checks and the shared manifest (#479).

Kept apart from the modules that import `bpy` so these rules have unit tests (tools/art/test_pipeline.py).
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re


AO_FLOOR = 0.35   # deep recesses went fully black under Unreal's lighting on top of the baked occlusion


def ao_floor(ao, floor: float = AO_FLOOR):
    """Hand-off ambient occlusion: 0..1 squeezed into floor..1, so nothing is baked fully dark. Works on a
    number or a numpy array. 1 stays 1 (open surfaces are untouched)."""
    if not 0.0 <= floor < 1.0:
        raise ValueError("floor must be in 0..1")
    return floor + (1.0 - floor) * ao


def check_id(text: str) -> str:
    """An asset id becomes a folder name: ASCII letters, digits and _ only."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", text):
        raise SystemExit(f"--id {text!r}: ASCII letters, digits and _ only (it becomes a folder name)")
    return text


def parse_place(text: str):
    """'x,y,yaw_deg' in sim metres and degrees, or '' for no placement. Call it before anything is built."""
    if not text:
        return None
    parts = text.split(",")
    try:
        values = [float(v) for v in parts]
    except ValueError:
        values = []
    if len(parts) != 3 or len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise SystemExit(f"--place {text!r}: want three finite numbers, x,y,yaw_deg")
    return {"x": values[0], "y": values[1], "yaw_deg": values[2]}


def update_manifest(root: pathlib.Path, entry: dict) -> pathlib.Path:
    """Adds or replaces one asset in <root>/manifest.json. The Unreal importer reads this file, so it is
    written to a temp file and moved into place: a reader never sees it half written."""
    path = root / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "assets": []}
    data["assets"] = [a for a in data["assets"] if a.get("id") != entry["id"]] + [entry]
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
    os.replace(tmp, path)
    return path
