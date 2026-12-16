"""Build a second, uniquely named private mesh set. Keep #980 untouched."""

from pathlib import Path
import sys
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mobility import SOURCE, digest, GROUPS, CONTACT, SETTLE, evaluate, FALLEN
from mobility_bake import ground, release, export
from aftermath_motion import drape, sample
from aftermath_clock import LANDINGS


def validate(rest, paths, grade):
    from armour_motion import travel

    if tuple(land for land, _ in paths) != LANDINGS:
        raise ValueError("Changed landing cues")
    for ids, (_, path) in zip(GROUPS, paths, strict=True):
        positions = np.stack([p for p, _ in path])
        lengths = np.linalg.norm(np.diff(positions, axis=1), axis=2)
        if lengths.min() < 0.143 or lengths.max() > 0.172:
            raise ValueError("Link spacing")
        print(ids, "spacing", lengths.min(), lengths.max(), flush=True)
    q = np.stack([evaluate(rest, paths, f) for f in range(CONTACT, SETTLE + 1)])
    if not np.allclose(
        q[0], rest[list(FALLEN)] + [travel(CONTACT), 0, 0], rtol=0, atol=1e-5
    ):
        raise ValueError("Discontinuous first pose")
    for f, row in enumerate(q, start=CONTACT):
        seat = rest[FALLEN[0], :8].mean(0) + [travel(f), 0, 0]
        if abs(travel(f) - sample(f)) > 1e-6 or not np.allclose(
            row[0, :8].mean(0), seat, atol=1e-5, rtol=0
        ):
            raise ValueError("Lost the attached end")
    clearance = (q[:, :, :, 2] - grade(q[:, :, :, 0], q[:, :, :, 1])).min(2)
    if clearance.min() < 0 or clearance[-1, 12:].max() > 0.014 or clearance[-1, 0] < 1:
        raise ValueError("Contact with road")
    drift = abs(q[-1] - q[-2]).max()
    if drift > 0.003:
        raise ValueError("Drifting after landing")
    print("Final clearance", clearance[-1].round(3), "drift", drift, flush=True)


def build(court, dest):
    model = court / "Field/Motorpool/Yard/adc_mbt.blend"
    if digest(model) != SOURCE:
        raise ValueError("Source changed")
    bpy.ops.wm.open_mainfile(
        filepath=str(court / "Organic/ValeOrganic.blend"),
        load_ui=False,
        use_scripts=False,
    )
    grade = ground(bpy.context.scene)
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
    ob = bpy.context.scene.objects["Linked tread"]
    rest = release(ob)
    paths = drape(rest, grade)
    validate(rest, paths, grade)
    export(ob, rest, paths, dest, variant="aftermath")


if __name__ == "__main__":
    court, vehicle, dest = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(vehicle).resolve(strict=True)))
    build(Path(court).resolve(strict=True), Path(dest).resolve())
