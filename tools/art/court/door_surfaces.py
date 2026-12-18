"""Blender 5.3. Reopen the private panels and carriers for the C++ contact query."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from door_fit import CM, load
from door_strip import header


def bake(folder, out):
    source = (folder/'doors.json').read_bytes()

    def read(name, record):
        triangles, _ = load(folder/name, record)
        return triangles*CM

    text = header(json.loads(source), sha256(source).hexdigest(), read)
    with (out/'door_surfaces.h').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(text)


if __name__ == '__main__':
    bake(*(Path(k).resolve() for k in sys.argv[sys.argv.index('--')+1:]))
