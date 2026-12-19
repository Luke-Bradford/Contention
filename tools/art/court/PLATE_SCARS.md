# Lasting marks on Run 13 light vehicle doors

Private art handoff for #907 and #916, 18 December 2026. The battle
presenter has [split doors](DOORS.md) and contact selection in #1147.
For its existing result and the optional [combined finish](DENTS.md),
use the local contact path there. No gameplay state changes here.

A confirmed glancing hit leaves a directional gouge with broken paint,
bright steel and a taper along the incoming tangent. A penetration
leaves an irregular dark pit, metal lip and feathered residue. These
change base colour, roughness and metal response. The driving skins keep
the vehicle atlas, normals and occlusion. Char uses the [wreck curve](WRECK_KIT.md)
with duller exposed edges. The material stays opaque. A pit has no depth,
ballistic effect or sight line through it.

## Bind once at arrival

1. Keep a `CourtDoor::Paint::History` with each vehicle's cosmetic
   `Panels` through culling and knockout. Clear both on a new vehicle or
   replay reset. Rebuild in event order when seeking. Do not attach the
   history to a pooled actor. There are 16 marks per vehicle at most,
   256 bytes of floats. One panel retains four. Replace the oldest scrape
   first. Only another penetration can evict a penetration.
2. Resolve the visible hit with #1121 and the original terminal line.
   For a confirmed bounce or penetration on `Surface::plate`, call
   `history.record(pose, driving, panels, contact, to-from, kind, radiusCm)`
   **before** changing that panel. The vector is travel in the drawn
   hull's frame, in UE cm. Use the same pose and faction as the resolver,
   e.g. `Side::adc_ltv_damaged` and `Paint::adc_ltv_driving`.
   `Finish::scrape` needs a nonzero tangent. Use `Finish::penetration`
   only for the corresponding verdict. Pass an art radius in 0.25–14 cm.
   The tests use a 6 cm scrape and 9 cm penetration to exercise large
   marks. These sizes are fixtures. Smaller impacts need smaller marks.
   Never infer a verdict from angle, health or a second damage event.
3. Consume each visible event once. A false return leaves paint alone.
   It does not veto a panel change. For a pane or fitting, a stale
   contact, a miss or no verdict, there is no paint addition.
   A repeated identical slot is ignored while present. The presenter
   owns event pairing, visibility and replay.
4. After the state transition, use `history.pack(drawn, key, shape)` for
   the **mesh being drawn**. Choose the matching `Paint::adc_ltv_driving`,
   `adc_ltv_burnt`, `adc_ltv_disabled` or `adc_ltv_turret_off`, or the
   corresponding `edp_ltv_*` set. Both driving poses share one sheet set.
   A missing door on the carrier returns zeros. A [loose panel](DOOR_FLIGHT.md)
   takes its own packed copy for the flying mesh, normally driving/bent.
   It keeps its paint through flight and rest, even if the wreck changes.
5. For marked bent metal use [the scored instance](DENTS.md). For
   other marked doors bind slot 0 on the door to `M_Plate13_adc`
   or `M_Plate13_edp` for driving, `M_Plate13_char` for wrecks. Reset old
   overrides and all 32 custom primitive floats when changing or pooling
   a mesh. An empty pack (width at index 3 is zero) leaves the original
   material. Write the full array with `SetCustomPrimitiveDataFloatArray`
   starting at 0 on a new binding or changed history. Do not write it
   per frame. The whole hull retains its animation channels. No decal
   actors, dynamic material instances, tick or extra geometry are needed
   for paint on an already split door. Retain the normal kit if unavailable.

The first four vectors are local sheet corners in cm with width in
the first W. The other four are normalized U,V, tangent angle in radians
and signed radius (positive pit, negative scrape, zero unused). U runs
toward the hinge, V up. Project each half of the folded sheet separately.
The vertex shader selects the face using the shared diagonal. Both
contact and sheet checks require a plane error below 1 mm. Only the
coarse vertices outside the original rim, where LOD2 drops the bevel,
get a 5.5 mm allowance. Interpolated validity rejects triangles that
share only one edge with the skin. Use the complete pack. An invalid
triangle on either half clears the width so the shader skips the panel.

## Private delivery and rebuild

In `Saved/Court/Metal907`, the generated include and JSON are at the root.
The three materials are under `Install/Content/Bench/Court/Combat/Plate13`.
Use the same package paths in a private stage. These SHA-256 values pin
the delivered files. Rebuilding Unreal packages may change their hashes.

```text
ac852eb298a8c6e60f14eed30fd08a987d46c026aea3475cce06b48a68ec48da  plate_sheets.h
c974e16f6beec1cdd56bf8a1f95c6daf9bbdea2c38374c404b078f2959182c91  plates.json
ecff9453dde909bd4a7739765dc6b42d87a34437f5e24b4c994a7888f3126483  M_Plate13_adc.uasset
43a90763fb1455fd30d93eddd940d1c9b6627a8871c41db4b1c37091cd15075b  M_Plate13_char.uasset
eb2c7101dddd3b2e0ac350f4ba67c1cfa4b6e6aed7d321058f12f17a3740db98  M_Plate13_edp.uasset
```

Set `$court` to the absolute path of `tools/art/court`, `$kit` to
`Saved/Court/Body916` and run from a fresh output directory. The
Blender pass reopens and checks the panel FBXs against the two manifests
in [DOORS.md](DOORS.md). The header names their digests. Keep the driving
digest aligned with `door_surfaces.h` before accepting a new kit.

```powershell
python -B -m unittest discover -s "$court" -p test_plate_geometry.py
blender -b --factory-startup --python-exit-code 1 -P "$court/plate_fit.py" -- "$kit/Panels" "$kit/Ash" .
cl /std:c++20 /EHsc /W4 /WX /O2 "$court/test_plate_scars.cpp"
.\test_plate_scars.exe
cl /std:c++20 /EHsc /W4 /WX /O2 /DCOURT_PLATES /I. "/I$court" "$court/test_plate_scars.cpp"
.\test_plate_scars.exe
```

In an isolated UE 5.8 project copy the Run13 ADC and EDP atlases and
original materials, the Body916 DoorTest/Run13 kit and the Char907
Wreck13 kit at their original paths. Add the court directory to the
Python import path. Import `plate_import` and call `plate_import.run()`
once without an existing Plate13 folder. Close the process. After the
editor gap, on a fresh blank stage with rendering enabled, import
`plate_probe` and pass the output `pathlib.Path` for `plates.json` to
`plate_probe.run`. Check for material compilation and usage failures as
well as the log line `PLATE checked 96 panels at two scales`. Each row
lists alternating pit and scrape pixel counts in `SITES` order.

## What was measured

Independent stages on cb9027c plus this change, 18 December. Blender
checked 72 driving meshes across three LODs and 72 wreck pieces. Native
tests cover both triangles, state changes, invalid contacts, the
four-mark bound and transfer through all three wreck poses.

At 1920-wide pixel scale, 50° FOV and the 40/150 m game pitches, six
sites per panel were tested separately for each finish. Count a pixel
when the absolute change in summed linear base RGB exceeds .01. A separate
Blender ray into each private FBX identified sites with no metal in front
of the contact centre. To repeat the visibility split, interpolate
`A + min(u,v)(C−A) + max(u−v,0)(B−A) + max(v−u,0)(D−A)` in the
probe's door transform. Cast from 180 cm back toward each site along
the camera ray. Count centres whose first surface lies within 0.05 cm
of the site. All 420 clear sites at 40 m changed for both
finishes. At 150 m, 407 of 408 changed for a penetration and 406 for a
scrape. At the three misses the closest exposed pixel centres sampled
roughly 10–19 cm away on the rear plate. The median clear scrape affected
26 pixels at 40 m and three at 150 m. Preserve the larger cues at distance.
Empty and reset finishes showed no change at this threshold.

A separate lit 1920×1080 SM6 trial on an RTX 2080 Ti compared five
stationary burnt carriers with 20 split doors, alternating the original
and four-mark finishes. Eight paired blocks per height, 12 captures per
block per finish, two warmups before each. The median paired difference
between block medians was +0.076 ms at 40 m and −0.028 ms at 150 m.
Individual differences at 40 m ranged from −0.428 to +1.269 ms. This
includes synchronized pixel readback and is within run variation.
It excludes first split, particles and the battle. Check those costs,
two simultaneous hits while turning, loss of visibility, release,
relighting in fire and state after camera return in Vale before acceptance.
