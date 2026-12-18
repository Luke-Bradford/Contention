"""Read the private gas grid in Blender, before lighting and packing."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from column_bake import density
from muzzle_gas import COUNT, SHAPE, STEP


def extract(cache, out):
    fields = np.zeros((COUNT, 64, 32, 32), 'f')
    for i in range(1, COUNT):
        a = density(cache/'data'/f'fluid_data_{i+1:04}.vdb', SHAPE, STEP)
        fields[i] = a.reshape(64, 2, 32, 2, 32, 2).mean((1, 3, 5))
    with out.open('xb') as f:
        np.save(f, fields, allow_pickle=False)


if __name__ == '__main__':
    extract(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
