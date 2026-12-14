# Tram street frontage

Open **Saved/Art/index.html → City → Compare**. The left frame shows four
buildings of equal width and height with different fittings. On the right
only the third building stays the same. Compare the roofs, the side passage
and where the entrances meet the street. Use **Tram works** for the two shops
and the flats. **Game cameras** pairs the 90 m view and also shows both
layouts at 40 and 150 m. **Fighting → Local damage → Compare** switches two
window assemblies on the retained building. All frames come from Unreal on
a separate tram test level. Brodek remains the playable map.

## Authoring and identity

These are three original properties designed for particular lots. Their
floor heights, entrances, frontage widths and setbacks change together. A
cosmetic random draw cannot safely substitute one footprint for another.
The fixed map and parcel ID seed the wear field. Each named elevation,
storey and bay has an independent sequence for its finish and fittings.
The stair uses its own key. The geometry test rejects drains placed across
street openings and an opening appearing twice under the same name.

| Address | Use | Storeys | Width × depth, m | Setback, m | Body triangles | Slots |
|---|---|---:|---:|---:|---:|---:|
| 21 | Bookshop with a splayed entrance | 5 | 18.64 × 11.42 | 0.16 | 34,604 | 27 |
| 23 | Photo shop and upper flat | 2 | 14.62 × 9.28 | 0.98 | 11,540 | 32 |
| 30 | Original rendered flats | 4 | 17.30 × 10.43 | 0.58 | See [Works](PROOF.md) | 31 |
| 37 | Concrete flats with a lift and loggias | 6 | 15.36 × 10.24 | 0.64 | 28,488 | 29 |

Properties 21 and 23 meet at the same boundary. The upper wall of 21
remains exposed. Each pivot is on the ground at the centre of the footprint
rectangle. Steps, eaves and signs project beyond the footprint. Number 21
also has a chamfer at the west corner. The two commercial properties each
have one separate non-Nanite glass mesh, together 10 panes, 20 triangles
and one material slot per mesh. Including those two layers, the three
properties total 74,652 triangles and 90 slots against 152,636 triangles
and 89 slots for the same lots in the control. The glass sits in front of shelves,
individual books, a print rack and four framed views.

**Saved/Court/Fronts/Build/fronts.json** contains the plots, measurements
and the opening register. A centre in this register describes the centre
of the lower edge in the author's street frame. Subtract half the plot
depth from Y for the FBX pivot. The numeric glass codes are local to this
export. Use the named site and lot ID to retain identity across edits.
The body FBXs carry 169 glazed openings in UV1. They include the backing
glass behind the displays. The roller shutter has a registered bay with
no glass. Rain exposed edges and threshold wear follow the new geometry
on UV2. The front charts cover 24 m each. Other elevations use the
existing side treatment. UV0 controls material scale, including smaller
brick courses on these models.

The sources are [fronts.py](fronts.py) and [front_details.py](front_details.py).
The street uses the existing [Works](PROOF.md) geometry and ambientCG
materials. The raised letters reuse the grocer's original alphabet. The
pictures are unchanged local game renders of the cottage, barn, pines and
parked saloon in the [Grove](GROVE.md) and [Saloon](SALOON.md) studies.
The Unreal print shader samples them using a single material slot. Their
paths are recorded in the build hashes. The private city concepts in
`D:/Contention/work/concept-city` informed the comparison of building
heights, ageing and roof forms.

## What was checked

- The private copy uses 2,426 files and the [Loads](LOADS.md) runtime.
  The game DLL hash starts with `8b3181edeb88`. The binary came from
  the unreal-309 checkout at `f5e45cd` with tree fading work in progress.
  Original street packages and the original map are read only. The editor
  checks its project path before saving in **Saved/Court/Fronts/Trial**.
- Blender read back the dimensions, material slots, triangles and UVs, the
  73, 21 and 75 glazing codes and the two display layers. Unreal reloaded
  the saved street and checked the placements and material assignments.
  All 182 surrounding static mesh actors kept their transforms and materials.
- There are 20 matched views for each of the three runs. Captures use
  1920 × 1080, Epic, 100% resolution, texture streaming off and a 60 fps cap.
  The overcast pass uses sky tint (1, .94, .92) at EV100 11.96. The second
  pass uses low sun at EV100 12.1. The settings are local to this study.
  These are visual checks. No uncapped performance result follows from them.
- In three samples on the changed properties, between 74.9% and 77.3% of
  pixels crossed a 25-level RGB difference under cloud. The sample on
  number 30 changed by 0.008%. In the 40, 90 and 150 m frames respectively,
  34.1%, 14.4% and 4.9% of the whole image changed. At 150 m the low
  shop and end block read principally through the roofline.
- The Loss pass reuses the intact neighbours and changes the two window
  inserts at number 30 together. Changes in the two facade samples were
  70.4% and 83.2%. Outside the two exclusion rectangles the fraction was
  below 0.004%. No live event selected those states. The three new
  buildings still need their own damage parts, access and collision checks.

## Rebuild

Start with the installed tram test street and a verified Loads runtime
matching the current engine. Run the copy command once for a fresh trial.
The capture script takes the shared editor reservation. Run each stage
separately and check its exit before proceeding. Reuse the Even control
only while the source level, executable and camera script remain identical.

```powershell
python tools/art/court/front_project.py --copy
.\tools\art\court\fronts.ps1 -Mode Even
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_fronts.py
python tools/art/court/front_bake.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/front_readback.py
.\tools\art\court\fronts.ps1 -Mode Fronts
.\tools\art\court\fronts.ps1 -Mode Loss
python tools/art/court/front_project.py --full
python tools/art/court/front_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads --fronts
```

## Still visible

The photo shop's display has median screen luma 82 under cloud and 29 in
low sun on an 8-bit scale. The wall and window sample upstairs drops from
161 to 73. The sky sample in the row spans only 191 to 192 under cloud
and 134 to 134 in low sun between the tenth and ninetieth percentiles.
These are display measurements with different exposure settings. For the
next lighting test, check shaded and sunlit grey cards and the sky response
before altering material colours.

To repeat those checks, use the Fronts run, Rec. 709 luma weights on
the displayed RGB values and rectangles in pixels from the upper left.
The shop and shopSun crops are (928, 728) to (1631, 902) for the display
and (900, 186) to (1430, 479) for the upper storey. The row and rowSun sky
crop runs from (550, 46) to (1306, 165). Exclude the bottom and right edges.

The distant towers repeat and the new roofs need more variation in repairs,
flashing and staining. The bookshop's side wall is unusually bare. A tree
overlaps its stair door from the front camera. The alley fence ends in open
space and the garden paths do not yet connect. At street level the lamp
arm cuts across the view of the flats. The low sun leaves the shops dark.
The front windows above the shops still approximate reflections. Review
these at game height and up close. Consolidate the material slots, inspect
the streaming and lighting cost, and agree the simulation geometry with
Claude before any shared placement. Luke's visual acceptance remains open.
