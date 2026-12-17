"""Write the staging material's local mask to a separate, create-only art folder."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from aftermath_scars import SPAN, EDGE, scars

HERE = Path(__file__).resolve().parent


def expected():
    return np.rint(scars()[::-1] * 255).astype("u1")


def inspect(path):
    with Image.open(path) as src:
        if (
            src.mode != "RGB"
            or src.format != "PNG"
            or src.size != (EDGE, EDGE)
            or not np.array_equal(expected(), np.array(src))
        ):
            raise ValueError("Contact mask, orientation or data changed")
    return {
        "presentation_only": True,
        "file": "Vale_scrape_ash.png",
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "size_px": [EDGE, EDGE],
        "span_m": [SPAN, SPAN],
        "basis": "Original local vehicle space at rest, before export rotation",
        "uv": ["0.5 + x/12", "0.5 - y/12"],
        "linear_rgb": ["dark drag", "exposed aggregate", "burn footprint"],
    }


def export(folder):
    folder.mkdir()
    path = folder / "Vale_scrape_ash.png"
    Image.fromarray(expected()).save(path)
    record = inspect(path)
    (folder / "aftermath_mask.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def verify(folder):
    record = json.loads((HERE / "aftermath_mask.json").read_bytes())
    if record != json.loads(
        (folder / "aftermath_mask.json").read_bytes()
    ) or record != inspect(folder / "Vale_scrape_ash.png"):
        raise ValueError("Contact mask handoff changed")


if __name__ == "__main__":
    mode, directory = sys.argv[1:]
    {"verify": verify, "export": export}[mode](Path(directory).resolve())
