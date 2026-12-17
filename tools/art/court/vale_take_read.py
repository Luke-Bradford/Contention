"""Independent readback. Run with -I -S and no support checkout on sys.path."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys


def hashes(folder, names):
    if folder.is_symlink() or folder.resolve(strict=True) != folder:
        raise ValueError("Linked review folder")
    result = {}
    for name in names:
        if not re.fullmatch(r"[a-z0-9_]+\.(mp4|webp)", name):
            raise ValueError("Unexpected review filename")
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
            raise ValueError("Changed review path")
        result[name] = sha256(path.read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve(strict=True)
    option = sys.argv[2:]
    if option not in (
        [],
        ["aftermath"],
        ["shear"],
        ["cooling"],
        ["volley"],
        ["cinders"],
    ):
        raise ValueError("Unexpected record")
    record = Path(__file__).with_name(
        option[0] + "_review.json" if option else "vale_take.json"
    )
    if not record.is_file() or record.is_symlink():
        raise ValueError("Missing or linked record next to the readback script")
    pins = json.loads(record.read_bytes())
    current = hashes(root / "review", pins["media"])
    if {p.name for p in (root / "review").iterdir()} != set(pins["media"]):
        raise ValueError("Incomplete release")
    if not option:
        controls = hashes(root.parent / "Junction/review", pins["earlier"])
    elif option == ["shear"]:
        controls = hashes(root.parent / "Aftermath/review", pins["controls"])
    else:
        controls = {}
    print(json.dumps([current, controls]))
