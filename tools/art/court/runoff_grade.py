"""Sample the private Vale road for the local cosmetic decal study."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_fire import VALE, checked
from runoff import N, STEP, ORIGIN


def survey(court):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    p = court / "Organic/ValeOrganic.blend"
    checked(p, VALE)
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False, use_scripts=False)
    street = bpy.context.scene.objects["SM_ValeStreet"]
    m = street.matrix_world
    inv = m.inverted()
    tree = BVHTree.FromObject(street, bpy.context.evaluated_depsgraph_get())
    ids = {mat.name.partition(".")[0]: i for i, mat in enumerate(street.data.materials)}
    road = ids["Metalling"]
    down = inv.to_3x3() @ Vector((0, 0, -1))
    heights = np.zeros((N, N), dtype="f")
    valid = np.zeros_like(heights, dtype=bool)
    for j in range(N):
        for i in range(N):
            x = ORIGIN[0] + STEP * (i + 0.5)
            y = ORIGIN[1] - STEP * (j + 0.5)
            p, _, face, _ = tree.ray_cast(inv @ Vector((x, y, 14)), down, 4.0)
            if p is not None:
                heights[j, i] = (m @ p).z
                valid[j, i] = street.data.polygons[face].material_index == road
    if valid.sum() < N * N * 0.15:
        raise ValueError("Missing asphalt")
    out = court / "Organic/Runoff/Grade"
    out.mkdir(exist_ok=False, parents=True)
    np.save(out / "asphalt.npy", valid)
    np.save(out / "grade.npy", heights)


if __name__ == "__main__":
    (arg,) = sys.argv[sys.argv.index("--") + 1 :]
    survey(Path(arg).resolve(strict=True))
