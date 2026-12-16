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

## Field rows and wood margins

The separate delivery is `Saved/Court/Organic/Copse/copse.json`.
Run `python tools/art/court/vale_copse.py Saved/Court/Organic/Copse --verify`
against the supplied files to check the digest and counts. Independent
regeneration can differ at rounding boundaries across math libraries.
Keep the original release in place and use a new sibling for trials.
This layer adds
311 canopy trees and 439 low shrubs, grouped around 24 of the 32 surveyed
field oaks and the five woods. The original #935 plants.json stays
unchanged. Only the new placements are in this file.

Each instance has a surveyed group ID, a map dressing asset key, x and y
in map metres, yaw in radians, and crown radius and height in metres.
Reflect y and yaw as for the original planting, sampling the same ground.
Keep the gaps. Use the scenario's seasonal set and retain the existing
simulation-owned trees. These supplemental placements are visual only.
Review obstruction, damage handling and frame cost in Battle before adoption.

Run the following from the repository root with the original private
plants.json and ValeOrganic.blend in Saved/Court/Organic.

```powershell
$out = 'Saved/Court/Organic/CopseCheck'
python tools/art/court/vale_copse.py $out
blender -b --factory-startup --disable-autoexec Saved/Court/Organic/ValeOrganic.blend --python-exit-code 1 -P tools/art/court/vale_copse_stage.py -- $out
```

The Blender preview measures spacing with existing Scots pine, autumn
broadleaf and scrub meshes. Birch, hornbeam and oak share the broadleaf
library in the study. Check species silhouettes and leaf state in Battle.
