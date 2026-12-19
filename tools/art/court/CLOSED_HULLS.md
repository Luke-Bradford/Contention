# Preserve the cabin on the first door hit

Run 13 ADC and EDP light vehicles · 19 December 2026 · #916 and #907

The old one-piece immobilised body already has damage on its right.
On both factions and all three detail levels, a Blender ray through
each right window missed the pane on that body. Switching to a carrier
with four whole doors can bring glass back, even on the far side of
a hit. A separate issue also affects intact vehicles. At the same
camera distance a smaller door drops detail before the body does.

The replacement keeps the vehicle on one mesh until the first panel
change or [local mark](DENTS.md). Both one-piece bodies carry exactly
the four whole doors of the [split kit](DOORS.md). Immobilisation still
uses the lowered, leaning hull and damaged running gear. Loose debris
and ground residue are omitted just as on the split carrier. They
belong at the event site. Keep any previously lost glass or bent or
missing panel on the split kit across immobilisation.

## For the Unreal installer

1. Verify the original Body916/Panels pin and the twelve FBXs against
   [closed_release.json](closed_release.json). The private pack is
   `Saved/Court/Closed907`. Its `hulls.json` SHA-256 is
   `5e36d1c80d4637a60485f3f5fbe5a1a55c39c09912310d39025eca7ce5e5e2a4`.
2. Import the four `<unit>_closed_<intact|damaged>_lod<0|1|2>.fbx` groups
   with UE 5.8 Interchange as for the driving kit. Verify triangle counts
   on **every** LOD. The legacy importer dropped 271 triangles on the
   first immobilised ADC test. Keep the Run13 faction material, full
   precision wheel UVs, three levels, no lightmap generation, no Nanite
   or collision. Copy each original matching Turret socket position.
   Check the turret, wheel motion and effect attachments after reload.
3. Leave the four hulls and the carriers on screen sizes 1, .3, .12.
   Use [door_lods.py](door_lods.py) during import on each of the 24
   separate driving door meshes, including broken and bent. The reference
   is that unit's damaged carrier. Apply after building all LODs and save.

```python
from door_lods import screen_sizes

sizes = screen_sizes(panel.get_bounds().sphere_radius,
                     damaged_carrier.get_bounds().sphere_radius)
mesh_tools.set_lod_screen_sizes(panel, sizes)
```

4. Only when the complete matching set is ready, use the new intact and
   damaged singles in place of the corresponding Run13 hulls for vehicles
   supporting the split kit. Keep the original fallback available.
   Reapply after a Run13 or door reimport. No changes to the authoritative
   hit, resolver, vehicle state, wreck kit or hit timing. No tick needed.

The ratio approximates equal switch distances. Centres and carrier
radii differ slightly, so independent switches can still separate
during zoom. Check turns, camera movement and split counts in Vale
on a mixed volley. Pair the first bounce with the actual strike.
Check wheels, glass and silhouette before and after immobilisation,
then the knocked-out vehicle. Live binding and acceptance remain open.

## Rebuild

From the repository root, with Blender 5.3 and an unused output folder.

```text
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/door_shell.py -- D:/Contention/work/assets-r13-army Saved/Court/Body916/Panels Saved/Court/ClosedRebuild
python -B -m unittest discover -s tools/art -p test_folded_door.py
```

The build reopens each FBX and compares its ordered triangle corners
against the pinned carrier and mounted panels. It checks the wheel
channels and only publishes after all twelve pass. The largest axis
difference was 0.000443 mm. FBX timestamps change on re-export.

## Private UE measurements

Tested on 6f0905d5 plus this change. One vehicle at a time with
its turret mounted over the Vale material,
1920×1080, horizontal FOV 50°, pitch −42.17779° at 40 m and −52.78174°
at 150 m. Directional light, shadows off. Swap between single and
all-whole split before adding a test scrape. Count pixels with absolute
linear luminance change over .004 in the central 338×208 region. Read
that region from the full frame. Changing FOV to crop first **changes
automatic LOD selection**.

Each range covers the two factions and two sides, broadside.
The original column uses the original hull and unscaled door sizes.
The matched column uses the new hull and radius-scaled sizes. The last
column isolates the intended mark on the facing front door.

| View | Original swap | Matched swap | Scrape alone |
| --- | ---: | ---: | ---: |
| Intact 40 m | 463–809 | 0 | 14–18 |
| Immobilised 40 m | 381–3316 | 0–1 | 17–33 |
| Intact 150 m | 1–9 | 0 | 2 |
| Immobilised 150 m | 9–240 | 0 | 2–5 |

Forcing just the doors to LOD1 at 40 m and LOD2 at 150 m reproduced
the new automatic result in all 16 cases at this threshold.
After a clean reload check all twelve triangle counts, materials, turret
positions and full precision UV settings. Repeat at 33° off broadside.
Here the matched swap changed at most one pixel at 40 m and none at
150 m. The test scrape dropped below threshold in one of eight oblique
150 m views. Both processes applied the panel screen sizes in memory.

A separate steady-state test on the same stage used 24 stationary
vehicles, evenly divided between factions and driving poses. Alternate
the matched singles against 24 carriers plus 96 panels with one right
front scrape per vehicle. On an RTX 2080 Ti, SM6, the median difference
per capture across three runs ranged from −0.038 to +0.120 ms at 40 m
and +0.008 to +0.123 ms at 150 m. Each run had eight warm-up pairs
and 30 measured pairs with three captures per side. Synchronous
readback is included. The test excludes component creation, shadows,
streaming and combat. Measure those in the live battle.
