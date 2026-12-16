"""One animated mesh of window and wall debris. The undeformed pose is the residue."""

from pathlib import Path
import sys

import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court_fbx import write_fbx, save_json
from house_clock import HIT, COUNT, FPS, CONTACT
from house_fall import broken
from house_stage import SCENE
from street_damage import digest, Chips
from street_stage import setup
from street_motion import texture, check, WIDTH

HEIGHT = SAMPLES = 64
TABLE = "T_west_6_Sash.exr"


def bake(root, dest):
    if digest(root / "ValeOrganic.blend") != SCENE:
        raise ValueError("Unrecognised stage")
    dest.mkdir(exist_ok=False)
    sc = setup(root, 40, 1280, 1)
    sc.view_layers[0].update()
    origin = sc.objects["west_6"].location.copy()
    pose, parts = broken(sc)
    count = sum(len(ob.data.vertices) for ob in parts)
    tracks = np.zeros((SAMPLES + 1, count, 3), "f")
    chips = Chips(0)
    land = []
    for age in range(SAMPLES + 1):
        pose(HIT + age if age < SAMPLES else COUNT - 1)
        index = 0
        for ob in parts:
            m = ob.data
            if not age:
                land.append(round(ob["land_s"], 5))
                col = m.color_attributes["Color"].data
                for poly in m.polygons:
                    chips.faces.append(tuple(index + i for i in poly.vertices))
                    chips.colors.extend(
                        [tuple(col[i].color) for i in poly.loop_indices]
                    )
            basis = Matrix.LocRotScale(
                ob.location - origin, ob.rotation_euler, ob.scale
            )
            for v in m.vertices:
                tracks[age, index] = Vector(CONTACT) if ob.hide_render else basis @ v.co
                index += 1
    if not np.array_equal(tracks[-1], tracks[-2]):
        raise ValueError("Final pose moves")
    tracks = tracks[:-1]
    chips.vertices = tracks[-1].tolist()
    ob = chips.make("SM_Vale_west_6_Sash")
    uv = ob.data.uv_layers.new(name="Motion")
    for loop in ob.data.loops:
        uv.data[loop.index].uv = ((loop.vertex_index + 0.5) / WIDTH, 1 - 0.5 / HEIGHT)
    values = texture(dest, tracks, table=TABLE, height=HEIGHT, rows=1)
    spec = write_fbx(
        ob,
        dest,
        plot="west_6",
        chips=len(parts),
        motion_bounds=[tracks.min((0, 1)).tolist(), tracks.max((0, 1)).tolist()],
    )
    error = check(dest, spec, 0, tracks, values, rows=1)
    save_json(
        dest / "house_motion.json",
        dict(
            table=TABLE,
            sha256=digest(dest / TABLE),
            format="RGBA16F",
            size=[WIDTH, HEIGHT],
            samples=SAMPLES,
            fps=FPS,
            rows_per_sample=1,
            max_error_m=error,
            mesh=spec,
            landing_s=land,
        ),
    )
    print(
        "Validated",
        count,
        "corners at",
        SAMPLES,
        "samples. Peak error in metres",
        error,
    )


if __name__ == "__main__":
    folder, path = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(folder).resolve(), Path(path).resolve())
