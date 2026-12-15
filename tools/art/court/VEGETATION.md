# Brodek planting study

Run vale_plan.py followed by vale_vegetation.py with NumPy and Pillow.
These offline placement rules supply points for Unreal PCG or an instanced
mesh loader. No new plugin settings, Megascans or purchased inputs are used.
The Blender preview uses the private Vale scene's trees and original blade
and leaf geometry.

Saved/Court/Field/BrodekVale/Organic/plants.json contains the map hash
and 30,595 instance records. Positions and sizes use map metres. Yaw is in
radians from east towards north. Sample the presentation surface at each
anchor, then reflect Y and yaw in Unreal. Keep the surveyed trees in their
existing state system. Gate the supplemental layers by distance and profile
before setting a density budget. The added plants are cosmetic.

Grass and scrub follow field margins, fences, gardens and road verges.
Rushes and alder use the water meadow. Fruit trees use village plots.
Road, building, wall, pond and entrance exclusions reserve space by plant
class. The clearance radius is a placement estimate. Wind, replacement
mesh bounds and the exact path to each door still need a Battle check.

In the private Blender study call vale_vegetation_stage.apply(folder) once,
after the edge pass. Check the leaf scale at 40 m and clusters at 150 m
beside the [Nagodzice aerial](https://commons.wikimedia.org/wiki/File:Nagodzice_aerial_2025.jpg).
The stage replaces long leaf triangles on deciduous trees and shrubs with
small inclined planes. Save a separate scene if needed. Keep the original
unchanged for repeat comparisons.
