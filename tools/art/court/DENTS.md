# Repeated hits on a folded door

Run 13 light vehicles · #916 and #907 · 19 December 2026

A bounce can take the paint off a whole door. A later penetration can
buckle it. Another strike can hit the same folded metal. Preserve the
direction and location of the first gouge through all three events.
The [buckle](CREASE.md) still follows the mesh preset. The [four local
marks](PLATE_SCARS.md) follow confirmed contacts. Pits are opaque surface
damage. No new hole, debris, collision or gameplay outcome comes from
a mark. Live binding and battle review remain open.

## Use the result already in the battle

In `UpdateDoorHits` from #1147, use the existing arrival order, pose,
`Resolve` result and `Respond` transition. Keep the simulation's verdict.
Do not run the art contact test a second time. Keep one
`CourtDoor::Paint::History` per participating vehicle through culling,
separate from pooled components. Reset it on recycling the vehicle.
Rebuild in arrival order on replay seek.

1. For `ESurface::Plate` only, before changing the skin, get
   `DoorMount(UnitId, Pose, Contact.Key, Pin, Rotation)` in the struck
   driving pose. Skip paint if unavailable. Map the four keys and three
   present skins by name. Map plate explicitly to `CourtDoor::Surface::plate`.
   The surface enums have different ordinals.
2. Fill a `CourtDoor::Contact` with that surface, key, observed skin
   `Was` and `local = Rotation.UnrotateVector(Contact.Point - Pin)`.
   Use the same inverse rotation on `Hit.To - Hit.From` for travel.
   Convert both vectors to `CourtDoor::Vec` in cm. Use the faction's
   driving sheets from the pinned `Metal907/plate_sheets.h`.
   Call `history.recordLocal(driving, current, contact, travel, kind, radiusCm)`
   with the current pre-change skin, mapped verdict and visual radius
   as in [plate scars](PLATE_SCARS.md). A failed paint addition never
   cancels a shape change. No second tracer, flash or sound.
3. Process that return value even when the shape also changed. Refresh
   the binding on either change, including bent to bent. Where the
   complete kit exists, split for `Doors.IsSplit() || history.any()` so
   the first scrape can show on a whole door. Preserve the single hull
   and wreck fallback for unsupported bodies. Keep the normal split
   behaviour if the optional finish is absent.
4. After the transition call `history.pack(drawn, key, shape)` with the
   actual mesh's sheets, including on wreck swaps. On release take the
   loose panel's own copy using its mesh and hide the empty slot. Bind
   all 32 floats to the separate door component starting at zero. Clear
   all 32 and remove overrides on reuse. Never change the hull's data.

| Slot 0 on the drawn door | No marks | With marks |
| --- | --- | --- |
| Whole or broken | Original | Metal907 plate material |
| Bent | Crease907 instance | Dent907 instance for this mesh |
| Missing | Hidden | Hidden |

Use `MI_` plus the mesh name without `SM_` in the respective folder.
Only change bindings on a hit, swap, visibility return or pool reuse.
Dent stores the four sheet corners in the instance with the unbent
width in the first W. It reads only mark vectors at float indices
16, 20, 24 and 28. This leaves the fold in place even at zero data.
Each hit changes colour, roughness and metal response over the existing
normal and chipped edges. No extra mesh pass on a split vehicle.

## Private build and check

Verify [these hashes](dent_release.json) under `Saved/Court/Dent907`.
The 43 packages in `Install/Content/Bench/Court/Dent` are for a private
stage. Keep the six Run13 textures and split meshes at their original
paths. Follow [the crease setup](CREASE.md) with the same pinned inputs
and a separate destination. Use a dedicated vehicle folder in the game
installer and avoid shipping Bench paths.

```python
import crease_import
dest = '/Game/Bench/Court/Dent'
crease_import.run(plates, folder, scored_root=dest)
```

In another process after the editor gap, with the original slot bindings
and both Crease and Dent installed, run the following in a blank stage.

```python
import crease_probe
crease_probe.run(plates, folder, scored_root=dest)
```

The probe checks empty and cleared data against the static finish,
indices, progressive strikes and the plate boundary. At 40 m a missing
increment requires a triangle blocking its centre. The probe reads
editor LOD 0 in that case. A warning about CPU access in cooked builds
is expected. Leave CPU access off in game. At 150 m the four
strikes together must change the plate. Keep individual chips small.

## Private measurements on 0d9a56b0 plus this change

UE 5.8, 1920-wide scale, 50° horizontal field, game pitches at both
heights. The pixel checks used a narrow field to reproduce the central
pixel scale. This can affect automatic mesh detail. Use the [full-frame
swap test](CLOSED_HULLS.md) for that transition and its corrected hulls.
These are fixed test sites and sizes. The battle log does
not contain the exact points or travel vectors.

* On 32 isolated bent meshes, 126/128 additions at 40 m and 109/128
  at 150 m changed summed linear base RGB by more than .01 somewhere.
  A separate Blender ray from the camera side to the mark centre
  (1 mm tolerance) found 112 clear centres at each height. Of these
  112 and 106 respectively changed. The two misses at 40 m were behind
  other geometry on EDP rear doors.
* On assembled carriers over the Vale material, two factions, two
  driving poses and three wrecks each, four doors each, the combined
  marks changed every facing panel at both heights. Under a directional
  light with shadows off, the median number of pixels changing by more
  than .004 in linear luminance was 160 and 14 on driving doors, 76 and
  9 on wrecks. Clear, restore and empty comparisons had no differences
  above threshold. An isolated first scrape on a whole door registered
  in 36/40 views at 40 m and 32/40 at 150 m. Keep silhouette, missing
  glass and the larger fold legible even when that scrape disappears.
* The material instruction estimate rose from 318 to 650 on driving
  doors and 301 to 632 on wrecks. Use it only on marked bent panels.
  Six stationary carriers, 24 bent doors, lit SM6 on an RTX 2080 Ti,
  1920×1080. Alternate static and four-hit finishes, eight warm-up
  pairs then 36 pairs of three captures per finish. Across three runs
  the median paired cost per capture ranged from −0.034 to +0.073 ms
  at 40 m and −0.011 to +0.011 ms at 150 m with synchronous readback.
  This does not measure the first split or establish a battle budget.

In Vale check two different side impacts, pane loss, a second hit on
bent metal, release where supported, a burning wreck and camera return.
Check the same event point and timing for shot, light and sound. Measure
the extra split vehicles, moving firelight and busy volleys before
acceptance.
