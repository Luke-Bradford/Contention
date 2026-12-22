"""Alder. One vertex mask for thin foliage, independent of autumn leaf colour."""

from math import sin
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bough import Plant, Z, keys, unit
from bough_export import down
import reed_mesh
import wattle


class Crown(Plant):
    """Record the actual folded sprays. A twig can have the colour of its leaves."""

    def __init__(self, kind, index):
        super().__init__(kind, index)
        self.fronds = []

    def stem(self, points, radii, tones, sides=4):
        first, start = len(self.vertices), len(self.triangles)
        super().stem(points, radii, tones, sides)
        if self.kind != "oak" or sides != 10:
            return
        end = first + len(points) * sides
        if (len(self.vertices) != end or len(self.paint) != end
                or len(self.triangles) - start != 2 * sides * (len(points) - 1)):
            raise ValueError("Unexpected trunk ring layout")
        # Follow the original trunk rings. Set a dark, recessed furrow between
        # adjacent ridges without moving a single branch or consuming randomness.
        del self.triangles[start:]
        for k, centre in enumerate(points):
            row = first + k * sides
            seam = len(self.vertices)
            for i in range(sides):
                a, b = row + i, row + (i + 1) % sides
                f = .46 + .18 * sin(3.72*i + .71*k)
                edge = self.vertices[a] + f * (self.vertices[b] - self.vertices[a])
                self.vertices.append(centre + .925 * (edge - centre))
                self.paint.append(.47 * self.paint[a])
                if k:
                    for m, n in ((a, seam+i), (seam+i, b)):
                        self.triangles.extend(((m-sides, n-sides, m), (m, n-sides, n)))

    def blade(self, a, direction, width, tone):
        first = len(self.vertices)
        # Modulate by position without changing the random branch skeleton.
        if self.kind in ("oak", "shrub"):
            x, y, z = a
            density = .5 + .5 * sin(1.83*x - 2.16*y + 1.4*sin(z*2.3) + self.index)
            if self.kind == "oak" and width > .099:
                # Split broad diamonds into two offset folds with separate tips.
                across = width * unit(np.array((-direction[1], direction[0], 0.0)))
                super().blade(a, .79*direction - 1.14*across + .61*width*Z, .66*width, .77*tone)
                direction = .93*direction + 1.03*across - .35*width*Z
                width *= .68
            width *= .94 + .34*density
            direction = direction * (.96 + .19*density)
            tone = tone * (1.01 - .25*density)
        super().blade(a, direction, width, tone)
        self.fronds.extend(range(first, len(self.vertices)))


def hedge_mask(vertices, faces):
    # Only the isolated two-triangle midrib emitted by Thorn's frond().
    # Neither the three-sided shoots nor the connected clods in a breach
    # should pass light, even when they have the same tint as fallen leaves.
    start = faces[:-1, 0]
    fan = (faces[:-1] == start[:, None] + [0, 1, 2]).all(1)
    fan &= (faces[1:] == start[:, None] + [0, 2, 3]).all(1)
    ids = start[fan, None] + np.arange(4)
    incidence = np.bincount(faces.ravel(), minlength=len(vertices))
    isolated = (incidence[ids] == [2, 1, 2, 1]).all(1)
    mask = np.zeros(len(vertices), bool)
    mask[ids[isolated]] = True
    return mask


def plants():
    for name, kind, index in keys():
        if kind not in ("oak", "grass", "shrub"):
            continue
        plant = Crown(kind, index)
        arrays = plant.build()
        mask = np.zeros(len(arrays[0]), bool)
        mask[plant.fronds] = True
        yield name, "Bough", arrays, mask
        if kind == "oak":
            yield name + "_down", "Bough", down(arrays), mask
    for name in reed_mesh.names():
        _, _, kind, i = name.split("_")
        clump = reed_mesh.Clump(kind, int(i))
        arrays = clump.build()
        yield name, "Reed", arrays, np.asarray(clump.thin)
    for prefix, count, build in (("SM_hedge_", 7, wattle.section), ("SM_hedge_cut_", 3, wattle.breach)):
        for i in range(count):
            arrays = build(i)
            yield prefix + str(i), "Thorn", arrays, hedge_mask(*arrays[:2])


def readback(folder, row):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = folder / (row["name"] + ".fbx")
    if bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False) != {"FINISHED"}:
        raise ValueError(path)
    obj, = bpy.context.scene.objects
    mesh = obj.data
    if obj.name != row["name"] or len(mesh.loops) != row["triangles"] * 3:
        raise ValueError("Reimported topology")
    attr = mesh.color_attributes["Paint"]
    rgba = np.empty((len(attr.data), 4), dtype="f")
    attr.data.foreach_get("color", rgba.ravel())
    if attr.domain == "POINT":
        indices = np.empty(len(mesh.loops), dtype="i")
        mesh.loops.foreach_get("vertex_index", indices)
        rgba = rgba[indices]
    alpha = rgba[:, 3].reshape(-1, 3)
    if (not np.isin(alpha, (0, 1)).all() or np.ptp(alpha, axis=1).any()
            or int(alpha[:, 0].sum()) != row["leaf_triangles"]):
        raise ValueError("Lost leaf channels on " + row["name"])


def export(folder, *, plants_fn=plants):
    import bpy
    from combat_export import array_mesh
    from court_fbx import save_json, write_fbx

    folder.mkdir()
    rows = []
    for name, slot, arrays, mask in plants_fn():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj = array_mesh(name, [arrays], slot)
        colours = obj.data.color_attributes["Paint"].data
        if len(colours) != len(mask) or len(obj.data.polygons) != len(arrays[1]):
            raise ValueError("Vertex remap " + name)
        rgba = np.empty((len(mask), 4), dtype="f")
        colours.foreach_get("color", rgba.ravel())
        rgba[:, 3] = mask
        colours.foreach_set("color", rgba.ravel())
        if slot == "Reed" or name.startswith("SM_grass"):
            for corner in obj.data.uv_layers.active.data:
                corner.uv *= 5
        tagged = mask[arrays[1]]
        if (tagged != tagged[:, :1]).any():
            raise ValueError("Mixed stem and leaf")
        row = write_fbx(obj, folder, leaf_triangles=int(tagged[:, 0].sum()))
        readback(folder, row)
        rows.append(row)
    save_json(folder / "alder.json", rows)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
