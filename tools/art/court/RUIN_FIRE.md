# Burnt ruin sections for Brodek · 17 December 2026

This is the art handoff for #714, #1035 and #916. The 17 December
`D:/Contention/work/1035/fire/fire.log` run reported zero slots charred on
village_house_1 and again on village_barn after its rebuild with the ruin
kit. The regular run-14 materials have no Tint parameter. The #1035 worktree
subsequently added a flat fallback. The second run (fire2, same date)
logged 24 charred slots for the house and 25 for the rebuilt barn.
Those runs predate this binding. This pack gives
the surviving sections a textured finish and measures real openings for
the fire emitters.

## Binding in the Unreal lane

The private pack is under `Saved/Court/Fire1035`. Preserve the paths under
`Install/Content`. [The release record](ruin_fire_release.json) pins the
package. The existing `/Game/Environment/Ruins/Textures` maps stay in
place. The new assets live under `/Game/Bench/Court/RuinFire`.

1. Read `ruin_fire.json` once at load, or convert the records at cook
   time. Key `pieces` by run-14 piece ID, removing the mesh's `SM_` prefix.
   The developer's Saved folder is local. Include the lookup in the build.
2. At fire stage 3 and 4, when assigning a ruin kit component, map
   `M_Ruin_<family>` to `M_BurntRuin_<family>`. Keep the `_Dust` suffix
   on translucent residue slots. Families are `render`, `brick` and
   `stone`. Do this before the flat fallback. Keep normal ruins unchanged
   after a blast without fire. Use the stage again on rebuild and reload.
   Restore normal materials when the building resets.
3. Set scalar `BurnTile` on the burnt material instance to that piece's
   integer `tile`. Cache by family, slot type and tile, sharing across
   buildings. The current kit batches identical pieces per component.
   Tile 0 is reserved for beams, roof fragments, rubble, corners and other
   pieces without an entry. Missing art should retain the fallback.
4. Use `openings` only on the matching installed wall or breach piece while
   the fire stage calls for flames or smoke. For each `xz_m = [x,z]` use
   local UE centimetres `(100*x, -5, 100*z)` and transform by the **instance**
   world transform, including the piece scale exactly once. Local exterior
   is +Y, along the wall is +X. The anchor is in the clear part of the hole.
   `span_m` describes its approximate bounding rectangle and `lintel_m`
   the top. Before transforming the centre, add `0.25 * min(span_m)` to z
   for smoke or subtract it for the ground-pivot flame base. Use these
   positions directly in the kit path. Skip the footprint path's 60 cm
   smoke lift, 40 cm outward shift and size-dependent flame drop here.
   For these window particles skip the half-size shift towards the camera
   in `PushFlip`. At 2.2 m that moves the foot 1.1 m and defeats the
   5 cm recess. Keep that shift for ground flashes. Keep the flame root
   narrow and depth-tested. Expand the smoke as it escapes. Cull distant
   small flames within the existing effect budget.
5. An empty opening list means no safe through-hole at every LOD. Do not
   invent a window there. Retain the current roof source and sim smoke
   disc. The sim controls stages, damage, garrison, visibility and roof loss.
   Keep the existing separate rules for standing models and procedural
   shells. Their openings require their own geometry. A full rubble ruin
   still burns low with no window emitters. Invalidate the lookup when the
   visible kit changes, even on the same storey count and fire stage.

## Surface and cost

The material retains the kit's original normal, occlusion, metallic and
vertex shading. Heat breaks the render into patches. Soot curls over each
lintel and up the reveal. Metal turns rusty, wood darkens and pale ash
settles across the wreckage. The world-space grain varies across copies
of a wall and stays in place when the camera moves. The 2048² mask holds
soot, heat and flaking in RGB. The 1024² repeat holds char, aggregate and
cracked mineral lines. Both use linear masks. The atlas reads the mesh's
local XZ position and limits the mip and footprint to the selected tile.

This adds three texture reads per shaded fragment, one on the lintel map
and two on the grain map. There is no extra mesh, decal or actor for the
burnt surface. Measure the two resident maps, material instances, draw
calls and frame time with the Unreal lane under the #1035 load of three
burning buildings and five burning wrecks. The number of apertures is
independent of the live particle budget.

UE 5.8 reloaded all six saved materials on D3D12 in a private project
with the existing kit. The translucent residue uses base colour and ORM
at runtime. Its saved normal map is omitted by the compiler in both
sets. Each burnt variant adds two textures. The following pixel shader
instruction counts are from the material editor statistics.

| Surface | Original | Burnt |
| --- | ---: | ---: |
| Render | 277 | 420 |
| Brick or stone | 277 | 407 |
| Render residue | 288 | 404 |
| Brick or stone residue | 288 | 393 |

These counts describe compiled shaders. They give no timing for the
actual screen coverage, instancing or overdraw. Use the measurement
below before enabling the new materials across a battle.

## Checks and limits

The original kit is pinned by its manifest and wall GLB hashes. Each
opening must remain clear in the combined projection of the three detail
levels. Across 174 wall and breach pieces, test 255 openings at each of
three detail levels for each origin. A fixed smoke lift of 60 cm above
these centres would hit masonry in 244 openings at one or more levels.
With the offsets in step 4 the minimum clearance to projected triangles
was 0.1534 m for the centre, 0.1456 m for smoke and 0.1521 m for flame.
The checker also casts two-sided rays from the recessed smoke and
flame roots towards the camera on both sides of the normal at 45° and
straight on, with pitches for 40 m and 150 m. All 9,180 rays cleared
their own unscaled pieces. Neighbouring components can still obscure a
root. Check the moving sprite edges in battle.

The following figures estimate projected area of the soot mask over the
first 0.7 m of masonry above an opening, at strength at least 0.4. The test
uses a box mip, a 1920 px viewport, the 50° horizontal field and the
log-height pitch bands from main at 0c884f1. It assumes unscaled pieces,
with LOD1 at 40 m and LOD2 at 150 m. Area uses the wall projection at the
ground focus and ignores occlusion, exposure and compression.

| Height | Angle from wall normal in plan | Minimum px² | Median px² |
| --- | --- | ---: | ---: |
| 40 m | 0° | 177.00 | 559.76 |
| 40 m | 45° | 129.07 | 396.98 |
| 150 m | 0° | 11.52 | 45.16 |
| 150 m | 45° | 8.14 | 31.93 |

The Unreal lane's 17 December `1035/budget/fire_budget.log` gives a
baseline on the slice scenario at 150 m with three sim fires and five
scripted wreck effects. Three successive eight-second windows averaged
14.21 ms with building effects on, 14.34 ms off and 13.97 ms back on.
The order and scene changed over time. This run predates the new surfaces
and cannot establish their cost. Repeat with the material assignment
itself toggled and the effect count held steady.

Battle checks remain open. Look for contact at both camera heights,
especially at grazing angles and on scaled walls. Check the barn after
its rebuild, the house while already damaged, a cold ruin, a non-burning
breach, the same building after reload and the stage 4 transition with
the flames gone. Check signs of repetition, lost highlights and black
rectangles where translucent skirts overlap.

## Rebuild

Run from the repository root with Python, NumPy and Pillow on the art
machine. Use a new directory and keep existing deliveries unchanged.

```powershell
$kit = 'D:/Contention/work/assets-r14-ruins-b'
$out = 'Saved/Court/Fire1035Rebuild'
python -B tools/art/court/ruin_burn.py $kit $out
python -B tools/art/court/ruin_fire_check.py $kit $out
python -B -m unittest discover -s tools/art/court -p test_ruin_burn.py
```

For UE 5.8 use a private project containing a copy of the existing
Environment/Ruins directory. Set `CONTENTION_RUIN_FIRE` to the absolute
bake directory and `CONTENTION_RUIN_KIT` to the run-14 directory containing
manifest.json. The bounds check allows 2 mm of import rounding.
Run [ruin_fire_import.py](ruin_fire_import.py) by Python
commandlet in a clean stage, then reopen it in a D3D12 commandlet with
`-AllowCommandletRendering` and `CONTENTION_RUIN_FIRE_VERIFY=1`. Respect the
shared editor lock and the 60-second gap. The checked release is pinned.
A changed kit or a different PNG encoder needs fresh verification.
To verify the eight delivered packages and nine dependencies as well,
supply the live project root as the third argument to the checker from
a checkout with both the release and original content available.

```powershell
python -B tools/art/court/ruin_fire_check.py $kit Saved/Court/Fire1035 .
```
