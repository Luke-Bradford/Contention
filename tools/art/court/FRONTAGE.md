# Village gardens in Battle

Open **Saved/Art/index.html → Village → Gardens in Battle → Compare**. Use **Bare plots** and
**Revised** to check the same entrance. **Garden details** shows the bench,
stone flags, brick paving and winter borders. **Gardens at height** gives
each plot a 40, 90 and 150 m view plus 40 m in low sun. These are captures
from two private copies of Battle. The game packages in the shared checkout
are unchanged.

## What varies

The [three-plot comparison](LANE.md) isolates a single house mesh with
different paint, fittings and wear. [Front gardens](LINDEN.md#front-gardens)
tests choices of gate, setback, paving and pots in a Blender street.
For the Battle pair the surroundings determine the main design. The houses
are different models. Keep the obvious, large differences legible from above.

- At the pink house by the car, broad stone flags meet a straight 1.52 m
  step. A narrow path leads round a clipped hedge to a worn painted seat.
- At the corner house by the barn, warm staggered clay pavers turn to meet
  the 1.178 m step. Stone edging, looser planting and a second route towards
  the outbuilding leave the front door visible.

[The garden builder](frontage_form.py) uses each permanent map and building
ID and a separate seed for each bed, walk, seat or side path. Individual
pavers have their own corner losses, colour, height and tilt. The main path
follows surveyed door and gate positions. Bed layouts and the bench position
were chosen by hand. Placement and finish are fixed at export. There is no
runtime reshuffle. The simulation random stream is untouched.

[The survey](BLOOM.md#garden-layout) places the gates at (523, 471) and
(523, 531) m. The private actors sit on the local 0.10 m terrain lift.
Both keep the original houses, 60 opening IDs, fences, tracks and map data.
The [export](frontage_export.py) stores surface colour at face corners and
projects UVs in metres. [Import](frontage_import.py) reuses the house finishes,
with local Ground108, Concrete047A and Concrete048 scans for the paths and soil.
The new actors have no collision hulls and collision is disabled. The existing
track decals projected ruts onto foliage and stone so these two actors reject
all decals. That also excludes live marks on their surfaces.

## Checks

[The comparison](frontage_battle.py) pairs 24 cameras at 1920 × 1080 across
both light settings with matched logs and camera metadata. The page uses 22.
The grocer control had zero pixels with a channel difference above 22. On
returning to the steps, the mean maximum channel difference from the first
view was 1.78 levels with gardens and 1.62 without on the 0–255 scale.

Pixels changed from the bare plot by more than 22 in any channel inside the
projected entrance rectangle in overcast light follow. These indicate how
much of the view changed. They do not measure realism.

| Entrance | 40 m | 90 m | 150 m |
|---|---:|---:|---:|
| Corner house | 67,875 | 11,749 | 3,449 |
| Pink house | 37,206 | 5,978 | 1,744 |

The [tests](test_frontage.py) check the rotated approach, repeat generation,
mesh sections, camera order and positions. Vertices above 14 cm clear each
of 27 sampled path centres by more than 55 cm. Live movement through the gates
and clearance of complete triangles still need checking. The tall dry stems
look angular in silhouette. Some lawn and rear beds still look too uniform.

## Distance study

The gallery uses the detailed pair throughout. In a third private copy of
the same level, [the lighter build](frontage_distance.py) simplifies edge
facets, bench details, leaves and stalks. Only the two mesh packages change.
The [import check](frontage_far_check.py) compares material slots, pivots,
address, hulls and level identity. Both variations use conventional meshes.

| Plot | Detailed triangles | Reduced triangles |
|---|---:|---:|
| Corner | 119,644 | 22,186 |
| Pink | 126,962 | 21,809 |

Each bed now selects its surviving seed heads independently. The original
reduction counted faces across the whole garden. Omitting the bed by the
gate changed the pattern in six other beds. A regression test removes one
bed at each address at both levels of detail and compares all the remaining
vertices in face order, materials and face colours. This is a build test.
The private Battle trial still has one static garden mesh per address.

[The report](frontage_report.py) compares the same camera and light with
three versions of the level. Inside the projected rectangle it counts a pixel
if either mesh differs from the bare plot by over 22 in any channel. It then
measures how often the two meshes differ by over 22 on just those pixels.
This avoids diluting changes with the whole landscape.

| Entrance | 40 m overcast | 90 m overcast | 150 m overcast | 40 m low sun |
|---|---:|---:|---:|---:|
| Corner | 7.44% | 4.99% | 4.78% | 24.34% |
| Pink | 4.41% | 2.94% | 2.46% | 21.84% |

Keeping more leaves and restoring the longer edges of the pavers reduced
the low sun figures from 29.00% and 25.87%. The changes in the corner bed
are still easy to see at 40 m. The simpler leaves form larger dark shapes
and the joints stand out. Keep the detailed pair at this height.

The [low sun run](frontage_sun.ps1) checks the same camera positions at
all three heights. It returns to the corner at 90 m after visiting the
other house. Each run uses a separate process and the same light schedule.

| Entrance | 40 m | 90 m | 150 m |
|---|---:|---:|---:|
| Corner | 24.71% | 21.23% | 18.99% |
| Pink | 22.23% | 18.27% | 17.36% |

On returning to the corner the two versions differed on 21.32% of
the selected pixels. Comparing each version to its own earlier shot gave
0.03% for detailed geometry and 0.01% for reduced.
The low sun difference persists even at 150 m. Review shadow coverage and
the shape of the clumps before enabling automatic switching. These are
pixel differences within the garden area, not percentages of the whole screen.

The two mesh packages together went from 11,889,235 to 2,612,416 bytes.
This excludes shared textures. Each level loads a fixed pair of meshes.
These capped captures cannot establish frame cost or show a change
of detail during motion. The [engineering handoff](../../../docs/art/claude-brief.md#per-placement-appearance-and-glazing)
covers placement, persistence, decals and profiling.

## Rebuild

Start from the verified [planted window projects](BLOOM.md) and the same
editor build. Run from the main checkout. Each copy command is for first
setup in a fresh private directory. Keep the engine capture jobs sequential.
The full check reads the paired projects and the original survey inputs.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/frontage_survey.py"
python "$art/frontage_project.py" --copy
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/frontage_export.py"
& "$art/frontage.ps1" -Mode Control
& "$art/frontage.ps1" -Mode Import
& "$art/frontage.ps1" -Mode Frontage
python "$art/frontage_battle.py"
```

Use the combined [gallery command](ROSE.md#rebuild) for the current page.
The optional distance run uses its own level copy after the full import.

```powershell
python "$art/frontage_far_check.py" --copy
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/frontage_low.py"
& "$art/frontage_far.ps1" -Mode Import
& "$art/frontage_far.ps1" -Mode Distance
python "$art/frontage_report.py"
& "$art/frontage_sun.ps1" -Mode Control
& "$art/frontage_sun.ps1" -Mode Frontage
& "$art/frontage_sun.ps1" -Mode Distance
python "$art/frontage_report.py" --sun
```

Review `comparison.json`, `Distance/measure.json` and `Distance/Sun/measure.json` under
`Saved/Court/Field/Frontage`. All media and binary trials stay private.
