"""Blender batch for the standing and downed meshes in the Court handoff."""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bough import Plant, keys


def down(tree):
    """Keep the existing +Z length and 90° fall. In this frame +X points down."""
    v, f, c = tree
    v = v.copy()
    h = v[:, 2].max()
    x, y, z = v.T
    # A propped butt at the stump, the bole drooping onto its lower limbs.
    # The current view lifts by .05 H and sinks the foot by five centimetres.
    settle = np.clip(z / (0.35 * h), 0, 1)
    x += 0.024 * h * settle
    # A crown several metres deep cannot rotate rigidly into the ground.
    # Splay the low branches sideways and fold their ends under the canopy.
    floor = 0.05 * h - 0.05
    depth = np.maximum(x - floor + 0.16, 0)
    y += 0.41 * np.tanh(y * 3) * depth
    x += 0.16 * np.tanh(depth / 0.16) - depth
    return v, f, c


def export(dest):
    import bpy
    from combat_export import array_mesh
    from court_fbx import save_json, write_fbx
    from wreck_lod import load

    dest.mkdir(parents=True, exist_ok=False)
    records = []

    def write(name, arrays):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob = array_mesh(name, [arrays], "Bough")
        # The handoff validates UV span even on sub-metre clumps.
        if name.startswith("SM_grass"):
            for corner in ob.data.uv_layers.active.data:
                corner.uv *= 5.0
        rec = write_fbx(ob, dest)
        load(dest / (name + ".fbx"), rec)
        records.append(rec)

    for name, kind, index in keys():
        tree = Plant(kind, index).build()
        write(name, tree)
        if name.startswith("SM_tree"):
            write(name + "_down", down(tree))
    save_json(dest / "bough.json", records)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
