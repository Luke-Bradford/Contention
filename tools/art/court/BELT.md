# Deployed machine guns in grass · #916 and #1031

The gun, belt and tin already share a single slot on the bipod mesh.
Keep it that way. These finishes reuse the soldier's base colour,
normal, packed ORM and brightness. Local position in centimetres
separates the scuffed cover from the blackened sides, the rubbed lid
from the darker tin and the brass from the webbing. At LOD2 the
opening and ribbon carry the suggestions of folded and hanging rounds.
There is no emissive term, extra texture sample, geometry or pass.

## Trial in the battle

Check [the three hashes](belt_release.json) under the local
`Saved/Court/Belt1031` delivery. In the Unreal lane's copy, overlay
`Install/Content` on `Content`. For `adc` and `edp`, use
`/Game/Bench/Court/Belt/MI_Belt_<side>` only on slot 0 of
`/Game/Units/Crew/SM_Crew_<side>_gpmg_deployed`. Keep
`MI_SoldierKit_<side>` as the fallback. A component that swaps carried
and deployed meshes must also clear any override when leaving the
deployed state. Leave the kit master, carried gun and launchers alone.
The original [crew delivery](CREW_KIT.md) is unchanged.

If kit brightness or textures change, rebuild both instances.
In a clean private project with the imported crew and soldier kit,
enable Python, Editor Scripting Utilities and Procedural Mesh Component.
Put this directory on Python's search path and call
`belt_import.run()`. It checks the two original slots and probes four
regions of all six LODs before creating the assets. It refuses an
existing output directory. Reopen and call `belt_import.run(verify=True)`
before binding. The hashes identify this delivery only.

## Contrast check

Run `belt_gpu.run()` and `belt_gpu.run(low_sun=True)` in a blank
rendering-enabled D3D12 SM6 stage with M_ValeGround, the three SM_grass meshes,
M_Cover_grass and their dependencies. The check reads linear scene
colour in memory from a 64 × 56 crop with the pixel scale of a
1920-wide view at 50° horizontal FOV. Seven clumps surround the gun
on a plane at two Vale world positions. A single directional light
isolates reflectance. Shadows and the operator are excluded.

For each pose compare the gun hidden, stock and worn. Both finishes
use the same pixels, the union of their differences from the empty
view above 0.001 luminance. Measure RMS luminance difference from
the empty view and between direct neighbours within the mask.
These are contrast checks before display processing. They cannot
prove that someone can identify the weapon during play.

At 40 m both measurements must improve in every view. At 150 m
the mask is small enough that a single blade can change the result.
Require a majority of gains and a median ratio above one for each
side and metric at each elevation. A zero baseline counts towards
wins or ties by direct comparison and is reported separately. Omit
it from ratios. If all baselines are zero, only the win count applies.

Each patch also gets a 40 m check of every LOD at camera yaw 32°
with the second light bearing. With the light off, discard two reads
after each state change. Require two consecutive dark reads after
that, within eight total. Log the last bright read (zero if none)
and check for any visible gun. An unknown camera height is an error.

### 18 December 2026 · private UE 5.8

LOD2 with both sides, two patches, two bearings per sun elevation
and both cameras. The 40° light uses eight camera headings, the 23°
light uses 24. Each entry shows the median worn/stock ratio of paired
measurements and the count above one. Kit brightness was 1.0.

| Sun | Camera | Against grass | Within gun |
| --- | --- | --- | --- |
| 40° | 40 m | 1.45 · 64/64 | 1.73 · 64/64 |
| 40° | 150 m | 1.41 · 64/64 | 2.41 · 64/64 |
| 23° | 40 m | 1.48 · 192/192 | 1.63 · 192/192 |
| 23° | 150 m | 1.36 · 188/192 | 1.61 · 176/192 |

At 150 m under low sun the visible mask covered only 13–27 pixels.
The four losses against grass were all at camera yaw 88° with sun
yaw 97°. The worst retained 57% of the original contrast. Include
that side view and a slow orbit through it in battle. Also check
the gunner's silhouette against grass, flicker between LODs, material
reset on pack-up and frame cost during bursts. These remain open.
