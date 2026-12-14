# A second house on the lane

Open **Saved/Art/index.html → Village**. **Front gardens** shows three
addresses with independent gates, paths and planting. **Village rooflines**
compares two different structures in the middle of the same studio street.
**One house, three plots** isolates the effect of changing the finish and
fittings while keeping a single main mesh.

Use **Corner house in Battle** and **Corner house at height** to see the
second model in Unreal. Select **Compare**, then move between cameras.
**Installed** uses the stock building on this plot. **Revised** replaces
it in the private game. The [first house](ROSE.md) and [fences](PICKET.md)
are present in both copies. The two buildings occupy separate plots in
Battle. The three adjoining gardens and lane exist only in the Blender
study. The shared game has received no replacement packages.

## Construction and fit

- The [survey](linden_survey.py) reads the checked Run 20 source of
  `village_house_5` by the barn. The seven hull vertices span 21 × 16 m.
  The main range and wing have different bearings. [Joinery](linden_house.py)
  uses each wall's actual tangent and outward normal. Calculating depth
  along world axes left gaps at the ends of the balcony rail.
- The two doors and two entry windows retain their measured opening
  centres. The west and east doors sit 58 and 55 cm along the wall from
  the corner intersections of the original cell rays. Preserve these
  offsets when checking access. The pivot is the polygon area centroid
  at (538.0764, 530.1147) m. The private import reads back socket bounds
  at (−1007.64, −788.53, 0) and (1092.36, 811.47, 0) cm in Unreal space.
- [Roof](linden_roof.py) has a hipped main range and gabled lower wing.
  A shallow balcony with returned rails faces north. The west elevation
  has two segmental arches, a narrow upper light and a corner entrance.
  Local reference material came from the Run 20 house bench contact sheet,
  including the Bonov and Rouch views and chimney study. Surface scans
  and sky use the same local library as [Rose](ROSE.md).
- The [FBX check](linden_export.py) reopened one 119,674-triangle source
  mesh with three UV sets, eight slots and a colour attribute. It found
  88 panes and 31 distinct opening IDs. The narrow timber faces needed
  their grain along the long edges to survive half precision UVs.
  The [private import](linden_import.py) uses its own wear maps and three
  material instances. It retained all 31 IDs with Nanite enabled. The
  commandlet finished with zero errors and warnings.

## Paired views

The [Blender check](linden_check.py) ties six frames to the export and
the same two street cameras, lights and neighbouring plots used for the
[linked houses](LANE.md). It checks the replaced centre. The [game check](linden_battle.py)
uses two private projects with the same runtime and map. The second
was copied from 3,492 checked files before import. Twelve pairs passed
the camera, light, project, material and frame checks in 1920 × 1080.

| Camera | Pixels changing by more than 22 in any 8-bit RGB channel |
|---|---:|
| West entrance from the lane | 259,674 |
| Detail of the door | 1,038,473 |
| Balcony | 1,502,452 |
| Barn side | 571,486 |
| Hip | 227,045 |
| 40 m | 99,316 |
| 90 m | 23,973 |
| 150 m | 7,712 |
| First house porch control | 149 |

The porch residual is below the 200-pixel control limit. The second
light also passed at the front, balcony and 40 m. The changes include
shadows and lighting. The capture runs include a frame cap and time
spent writing images. Use independent uncapped tests for performance.

## Front gardens

[Garden settings](lane_garden.py) use the permanent lot ID and a separate
seed for each choice. Changing pots leaves the boundary and walk intact.
The [tests](test_garden.py) exercise ordering, adding an address, changing
only planting and checking gate clearance. Across 250 addresses the
boundary choices pass a repeat check at spacings from 1 through 15.

| Address | Boundary | Setback from door | Approach | Pots |
|---|---|---:|---|---:|
| 17 | Rails | 6.08 m | Setts | 2 |
| 18 | Brick | 6.58 m | Flags | 2 |
| 19 | Paling | 5.67 m | Slabs | 0 |

The [studio dressing](lane_views.py) includes alternating gatepost bonds,
worn timber, a rough verge, individual courses of paving, planted tubs
and a transverse road. It changes the ground around the buildings.
Reopening `Saved/Court/Field/Linden/Gardens/Gardens.blend` confirmed
three garden meshes, a shared main mesh for numbers 17 and 19, the
hipped model at 18, six packed images and 42 available external images.
The [comparison](lane_check.py) found no change over threshold in the
upper 395 rows of the front view and 221,701 changed pixels below row 595.
The generators for finishes and gardens are separate. The older three-lot
finish demonstration still repeats its main palette in a long row.

## Reproduction

Use the local assets and pinned [Rose project](ROSE.md). The first six
commands build the studio proof. Run the private project copy once.
Each editor call takes the shared reservation separately.

```powershell
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/linden_survey.py
python tools/art/court/linden_weather.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/linden_export.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/linden_views.py -- Lane Along House Roof Corner Landing
python tools/art/court/linden_check.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/lane_views.py -- Lane Along Gate Rails
python tools/art/court/lane_check.py
python tools/art/court/linden_project.py --copy --full
.\tools\art\court\rose.ps1 -House Linden -Mode Import
.\tools\art\court\rose.ps1 -House Linden -Mode Control
.\tools\art\court\rose.ps1 -Mode Linden
python tools/art/court/linden_battle.py
python tools/art/court/linden_density.py
```

## Remaining issues

The [projection check](linden_density.py) reads the 4096 × 2048 coat texture,
the wall chart, camera location and field of view. On the west wall a
single texture sample covers 11.75 × 9.15 mm. At the door patch this
projects to 2.64 × 2.61 screen pixels. The patch by the balcony projects
to 4.11 × 2.04 pixels per sample. At 40, 90 and 150 m the door patch
falls to approximately 0.45, 0.22 and 0.13 pixels per sample horizontally.
These estimates assume the nominal base plane and full texture resolution.
Filtering, compression, terrain, occlusion and mip selection can affect
the result. Test shared fine grain and a sharper edge at the exposed brick
in the close view before allocating larger maps to every building.

The cable meets a blank patch under the eaves. The current game derives
the endpoint from the occupied cell. Check it against the angled wall
before placing a ceramic fitting. The balcony fits, but
the glass reads grey and opaque, several sills have similar chips, and
the planters repeat stiff stems. Check the verge, gate, two thresholds,
local damage states and roof response with Claude. Profile before any
wider use. The shared rollout awaits Luke's visual review.
