# What reads at 40-150 m

Tags and gates: see SKILL.md. Derived values carry the weakest tag of their inputs.

## 1. Pixel footprint (the one formula)

- Game camera pitch from height `h` [disk: `PitchForHeight` in `Source/Contention/Private/ContentionCameraSettings.cpp`,
  bands in `Config/DefaultGame.ini`]: between two bands (close 12 m at -28, tactical 90 m at -50, operational
  1,500 m at -82), `t = ln(h / h_lo) / ln(h_hi / h_lo)`, `pitch = lerp(p_lo, p_hi, smoothstep(t))`.
- Slant distance to the frame centre `d = h / sin(|pitch|)`. Footprint of one pixel `= 2 * d * tan(hFOV / 2) / W`.
  With hFOV 50 and W 1920 [disk]: `d * 0.000486`. At screen percentage `s`, divide by `s / 100`.
- A length on a surface is multiplied by the sine of the angle between the view ray and that length: a vertical
  wall line by `cos(|pitch|)`, ground along the view by `sin(|pitch|)`, a roof slope of angle `a` facing the camera
  by `sin(|pitch| + a)`, facing away by `sin(abs(|pitch| - a))`.

| View | Pitch | Slant | cm per px | px per m | wall vertical | ground along view |
|---|---|---|---|---|---|---|
| Game camera at 40 m | -42.2 | 59.6 m | 2.9 | 34.5 | x0.74 | x0.67 |
| Game camera at 90 m (band) | -50 | 117.5 m | 5.7 | 17.5 | x0.64 | x0.77 |
| Game camera at 150 m | -52.8 | 188 m (frame bottom 162, top 243) | 9.2 | 10.9 | x0.60 | x0.80 |
| Look-shot script at 40 m | -52 | 50.8 m | 2.5 | 40 | x0.62 | x0.79 |

All rows are [disk]-derived. The look-shot script (`tools/unreal/run_village_look_shots.ps1`) keeps pitch -52 when it
drops to 40 m, which the game camera never does; judge from the game-camera rows. Examples: a 10 cm reveal shadow on
a wall is 2.6 px at 40 m and 0.7 px at 150 m; a 0.2 m ground patch is 1.7 px at 150 m; a 0.35 m roof course on a
45 degree roof is 12 px at 40 m facing the camera and under 1 px facing away.

## 2. Scales that matter, in metres [estimate]

| Band | What lives there | How it reads |
|---|---|---|
| Below 0.02 m | grain, chips, mortar colour | only as average colour, roughness and shading |
| 0.02-0.10 m | bevels, sills, kerb faces, tile butts, panel gaps | 1-4 px at 40 m, under 1 px at 150 m: geometry only if it casts a shadow or breaks a silhouette |
| 0.1-1 m | eaves, reveals, chimneys, gutters, porches, roof sag, wheels, stowage | form at every play distance: geometry |
| 0.2-3 m | repair patches, render and tile batches, worn path edges, mow lines, ground transitions | the finest colour band still seen at 150 m |
| 3-12 m (ground 2-8 m) | bay-to-bay and face-to-face variation; ground breakup | per-building variation, ground mid masks |
| 8-30 m | drainage, growth and use around buildings and yards | ground masks from site data |
| 50-200 m | field-to-field colour | field tint |
| 400 m and beyond | distance tiers | haze and silhouette only |

The "tidy model" read comes from errors in the 0.1-1 m form band and missing variation in the 0.2-12 m bands, not
from missing micro detail.

## 3. Geometry, baked normal or colour [estimate]

| Make it | When |
|---|---|
| Geometry | relief of 5 cm or more, a shadow 2 px long or more at 40 m, or a silhouette change |
| Baked normal | relief of 1-5 cm that breaks no silhouette (brick courses, tile edges, panel lines, bolts) |
| Colour and roughness | under 1 cm |

Bevel every visible hard edge even when sub-pixel: the bevel catches a 1 px highlight line [doc]. Widths are in
`buildings.md` section 2.

## 4. Texel density [estimate]

The screen resolves about 34 px per metre at 40 m, 25 on a wall (section 1). The mip sampled is about
`log2(texel density / screen px per m on that surface)`: a 256 px/m wall samples mip 3 at 40 m and mip 5 at 150 m.
Inspect that mip, not mip 0.

| Map | Density |
|---|---|
| Tiling layer sets (object-space projection in the pipeline) | 256 px/m; floor 128 |
| Trims, landmark details | 256-512 px/m |
| Background facades, far atlases | 64-128 px/m |
| The pipeline's unique mask and hand-off textures (`mask` UV) | pick `--mask-size` so the largest faces get at least 32 px/m, more where marks are narrow |
| Vehicles and canvas | 128-256 px/m |

A mark narrower than 3 texels of its map cannot keep a hard edge there: use a larger mask, a decal or geometry. The
old 512 px/m rule is first-person density [practice]; existing sets at 512 may stay.

## 5. Wasted effort

- Geometry or displacement under 2.5 cm on walls (the #705 trial displaced walls by at most 25 mm [disk]).
- Parallax occlusion on walls: no virtual shadow, swims at oblique angles. Only as a bounded 40 m experiment on one
  material with a frame-time delta and a visible native-pixel gain.
- Polishing a close-up. The close band at 12 m [disk] is a diagnostic view, not the bar (`open-questions.md`).
- Detail normals with no energy at the 40 m mip; texture density above the table on repeated faces.
- A global grade, saturation or exposure change to make a surface "look right".
