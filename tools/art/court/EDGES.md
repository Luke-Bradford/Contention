# Brodek Vale edge study

Run vale_plan.py followed by vale_edges.py in this directory with NumPy
and Pillow. The outputs under Saved/Court/Field/BrodekVale/Organic are
local art inputs. Match edges.json to the input map hash and the two PNG
hashes. Both images start at the southwest corner, run east across each
row and north down the file, four pixels per metre. Sample at map XY
divided by 1024. The parcel wash is sRGB. The second image packs linear
verge, track wear and pooled water in RGB. Use the last channel to lower
roughness. The small wet patches are art marks with no depth or physics.

Each hedge record gives a map XY anchor in metres, yaw from east towards
north in radians, nominal radius and height in metres and a parent feature.
Use the parent to follow the game's destruction state. The trees in these
records are visual accents. No cover or obstacles are added. Avoid double
drawing the old hedge boxes and wheel ribbons. The main road mesh stays.

For the local Blender comparison, call vale_edges_stage.apply(folder) on
the private BrodekVale scene with the Organic folder as a pathlib.Path.
This hides the original shelter belt collection, trims the old track
ribbons and opens the fence across Mill Lane in memory. Do not save over
the scene. The 40 m plots show uneven crowns and visible breaks. The 150 m
view still lacks fine grass and soil variation. Compare with the
[Kadłubiec aerial](https://commons.wikimedia.org/wiki/File:2022-05_Kad%C5%82ubiec_(13)_Z_lotu_ptaka.jpg)
and [Tykocin oblique](https://commons.wikimedia.org/wiki/File:Zabudowa_rynku_w_Tykocinie.jpg).
Battle captures remain pending.
