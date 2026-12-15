# Brodek Vale ground

Use the local Organic folder produced by the Vale edge pass (#921).
With NumPy and Pillow installed, run `python tools/art/court/vale_ground.py`
after the edge generator. It rejects mismatched map and image hashes.
Hashes identify the particular files in a release. NumPy trigonometry,
distance calculations and PNG compression may differ between platforms.
Verify each image against its own ground.json when rebaking elsewhere.
The public source contains no art binaries.

The ground.json record identifies two 4096 square PNGs. The first pixel
is in the southwest and rows run north. Sample at (x/1024, y/1024) in
map metres. Use the colour map as sRGB. Read the second map as linear RGB
for roughness, exposed soil and moisture. Keep the underlying grass
detail in dry areas. Mix soil over grass by green and mud over both by
blue. Wet wheel depressions have lower roughness. Broad colour and
cultivation lines run across the map without a repeat.

The Blender preview adds fine grain and bump. Set CONTENTION_CC0 to
the local ambientCG library with the original 2K-JPG Color images, one
directory per set. These are existing CC0 materials from the Brodek study.

| Set | Use | Local repeat length |
| --- | --- | --- |
| [Grass004](https://ambientcg.com/view?id=Grass004) | Meadow | 3.8 m |
| [Ground109](https://ambientcg.com/view?id=Ground109) | Soil | 4.7 m |
| [Ground112](https://ambientcg.com/view?id=Ground112) | Mud | 3.37 m |

After the edge preview call vale_ground_stage.apply(folder) in the same
Blender scene. Inspect wheel paths at 40 m and the change in tillage
direction at 150 m beside the
[Ścinawica photograph](https://commons.wikimedia.org/wiki/File:2025_%C5%9Acinawica_(4).jpg).
The fine scans use warped coordinates and different axes. Look for repeats
and filtering in the actual Battle material before acceptance. The camera
tests of the source art cannot assess the game's mips or frame time.
