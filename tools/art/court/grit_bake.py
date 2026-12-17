"""Write and re-open the 1024-point sheets in Blender. No scene or editor."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grit_layout import CUES, N
from grit_spray import spray
from street_motion import texture


def bake(dest):
    dest.mkdir()
    for cue in CUES:
        data = spray(cue)
        if np.any(data[-1]):
            raise ValueError("Expected an empty last row")
        # texture subtracts a rest row, which is zero here. Its readback
        # checks every pixel including alpha and the signed coordinates.
        actual = texture(dest, data, table=cue + ".exr", height=N, rows=1)
        result = actual[:, :, :3].copy()
        if not np.array_equal(result, data.astype("f2").astype("f")):
            raise ValueError("Point rows changed on export")
        np.save(dest.parent / (cue + ".npy"), result, allow_pickle=False)
        print(cue, actual.shape, float(np.abs(data[1:] - result[1:]).max()), flush=True)


if __name__ == "__main__":
    (folder,) = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(folder).resolve())
