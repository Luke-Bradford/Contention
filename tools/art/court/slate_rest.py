"""One static far mesh for each settled state. Keep corners on the source bake."""

import sys
from pathlib import Path
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slate_motion import panels, flight
from slate_plan import DX, DY, RIDGE, END
from court_fbx import write_fbx, save_json
from street_damage import Chips, PARENT
from street_verify import sha
from slate_verify import record, timetable, mesh


def rectangles(c):
    # Adjacent runs may merge within a moving panel only. Retain the four
    # distinct outer tile corners of each rectangle rather than filling gaps.
    blocks = np.array(c.vertices).reshape(-1, 8, 3)
    grid = {}
    for k, (x, y, _) in enumerate(blocks.mean(axis=1)):
        i, j = round((x - RIDGE) / DX - 0.5), round((y - END) / DY - 0.5)
        grid[i, j] = k
    if len(grid) != len(blocks):
        raise ValueError("Duplicate tile")
    while grid:
        top, left = min(grid)
        right = left
        while (top, right + 1) in grid:
            right += 1
        bottom = top
        while all((bottom + 1, j) in grid for j in range(left, right + 1)):
            bottom += 1
        yield [
            grid[top, left],
            grid[bottom, left],
            grid[bottom, right],
            grid[top, right],
        ]
        for i in range(top, bottom + 1):
            for j in range(left, right + 1):
                del grid[i, j]


def add(model, second):
    for key, c in panels(second).items():
        path, _ = flight(c, key, second)
        if key[0] < 0:
            start = len(model.vertices)
            model.vertices.extend(path[-1].tolist())
            model.faces.extend(tuple(start + k for k in face) for face in c.faces)
            model.colors.extend(c.colors)
            continue
        for corners in rectangles(c):
            start = len(model.vertices)
            for layer in [0, 4]:
                for j, k in enumerate(corners):
                    model.point(path[-1, k * 8 + j + layer])
            for i, face in enumerate(c.faces[:6]):
                model.faces.append(tuple(start + k for k in face))
                for j, k in enumerate(face):
                    model.colors.append(c.colors[24 * corners[k % 4] + 4 * i + j])


def build(source, dest):
    motion = record(source, "slate_motion.json")
    timetable(motion)
    for b in motion["batches"]:
        mesh(source, b["mesh"])
    dest.mkdir()
    records = []
    for second, state in enumerate(["Split", "Exposed"]):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        model = Chips(0)
        for batch in range(second + 1):
            add(model, bool(batch))
        ob = model.make(PARENT + "_" + state + "Rest_Far")
        parents = [b["mesh"]["sha256"] for b in motion["batches"][: second + 1]]
        spec = write_fbx(ob, dest, plot="west_6", at_rest=parents)
        path = dest / (ob.name + ".fbx")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(
            filepath=str(path), import_colors="LINEAR", use_anim=False
        )
        (ob,) = bpy.context.selected_objects
        ob.data.calc_loop_triangles()
        if (
            not np.allclose(ob.matrix_world, np.eye(4), atol=1e-5)
            or len(ob.data.loop_triangles) != spec["triangles"]
            or ob.data.color_attributes["Color"].domain != "CORNER"
            or ob.data.materials.keys() != ["ValeFracture"]
            or sha(path) != spec["sha256"]
        ):
            raise ValueError("Wrong rest mesh")
        records.append(spec)
        print(spec["name"], spec["triangles"], flush=True)
    save_json(dest / "slate_rest.json", dict(meshes=records))


if __name__ == "__main__":
    source, dest = sys.argv[sys.argv.index("--") + 1 :]
    build(Path(source).resolve(strict=True), Path(dest).resolve())
