# Fog street • shot register

The local reference is `D:/Contention/work/concept-city/city_street_40m_fog.png`, approved
as a target on 11 December. Its pixels are only used for viewing and measurement. See
`fog.json` for the object register with outlines in the 1672 × 941 reference frame.
The map is a static presentation test, isolated from Battle.

Preserve what worked on the tram line. Keep recesses, window variation, drainage, address seeds,
weathered and dry areas on the road, local damage and comparable gameplay cameras. Replace the
uniform street wall with the two different construction periods visible in this reference.

## Scale and tolerances

These are estimates from the local concept, calibrated against a 1.8 m person, a lane about 3.8 m
wide and 2.9 m storeys. The carriageway edges suggest a vanishing point near (716, 3). With a 58°
horizontal field of view this implies a camera pitch of −17.2° and yaw −85.65°. Projecting the
road edges, the two near building corners and the vehicle bases back to the horizontal plane
gives a height near 20.4 m. The painted perspective is approximate. The actual game shots use
the 40, 90 and 150 m bands. Compare the target only with the fixed view.

| Group | Placement and measurement from the target |
|---|---|
| Terrain and distance | Level street ending at a junction about 108 m from the eye. Beyond it a wooded court and distant apartments around 170 m. |
| Road | One unmarked carriageway 7.84 m wide. Cold asphalt, runoff, wet depressions and worn edges. |
| Paving and ground | One 5.25 m footway with tree pits and one 3.88 m path. Grass, soil and leaf banks to the west. |
| Near panel | Eight levels in a 55.4 × 7.83 m slab. Concrete panels, ochre gable and a low service parapet. |
| Near terrace | Four brick levels in 59 × 11.36 m. Hipped sheet roof with a 24.4° slope, multiple brick flues and entrance canopies. |
| Far roofs | One block seen at the end and two behind the terrace in the northeast. |
| Furnishings | Two curved lamps, entrance steps, utility pipes and wall fittings. |
| Canopy | Four trees along the west side, five to the east, three near the eye, grouped woodland beyond the junction. |
| Scale figures | Eight walkers, a burnt minibus at the kerb and the project's original survey wagon. |
| Clutter | Litter at kerbs and pits. Concentrate loose debris beside the wreck and the chipped walls. |

Use the project's first-pass centre and overlap limits, 10 percentage points for land use
and 20% for median linear luminance of matching patches. The approval decision stays open.

## Repeating the capture

Use the main checkout on the build machine. `fog.ps1` reserves the editor per job. Keep
the existing `/Game/Bench/Court/Proof/SM_CourtWagon` and the project's winter trees and
burnt minibus installed. The import is restricted to the art map and its private packages.

```powershell
$blender = "D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe"
$common = @("--background","--factory-startup","--disable-autoexec","--python-exit-code","1","-t","12","--python")
$kits = Join-Path (Get-Location) "Saved\Court\Fog\Kits"
& $blender @common tools/art/court/walker_kit.py -- --out $kits --mask-size 1024 --seed 6
& $blender @common tools/art/court/export_fog.py
python tools/art/court/fog_wear.py
& $blender @common tools/art/court/verify_fog.py
.\tools\art\court\fog.ps1 -Set Import
.\tools\art\court\fog.ps1 -Set Street
.\tools\art\court\fog.ps1 -Set Layout
.\tools\art\court\fog.ps1 -Set Cards
.\tools\art\court\fog.ps1 -Set Buffers
$folder = "Saved/Court/Fog/Layout"
python tools/art/match_report.py report --target "D:/Contention/work/concept-city/city_street_40m_fog.png" --game "$folder/Layout_01_target.png" --ids "$folder/Layout_02_ids.png" --scene-ids "$folder/ids.json" --register tools/art/court/fog.json --out "$folder/Review"
```

Read the report including failures and inspect the images before updating the private page
with `python tools/art/court/gallery.py --proof --works --fog`. Publication records work in
progress. It does not confer visual approval. The 18 group outlines were drawn before the
detailed build. Use the same camera, register and thresholds when iterating. To repeat the
mass study, pass `-- blockout` to the Blender export. This replaces the local study manifest.
Rebuild detail before publishing.

## Scope and sources

The near elevations, roof, people, saplings, pavement, street, garages and three background
blocks are original models. Geometry uses metric UVs and the Court export. One walker also
runs through the project's kit pipeline for an independent asset, bake and lower detail mesh.
The street uses the same source geometry with simple clothing materials. The combined column
is static. The side courts are scenery and have no pathfinding, unit orders or collision test.

All scan names used by `fog_detail.py` were checked against the local ambientCG CC0-1.0 manifest.
The sky uses `overcast_soil_puresky_2k.hdr` in the Poly Haven CC0-1.0 manifest. The reference
is displayed only in the private viewer. The wetness and paint wear masks come from
`fog_wear.py`. The project models used for the trees, minibus and survey wagon retain the
provenance listed in [PROOF.md](PROOF.md).

The detailed review uses High at 1920 × 1080, 100% screen percentage, fixed EV100 11.75,
8,100 lux broad direct light, 51° source angle, sky intensity 2,240, fog density 0.061 and
nonvolumetric height fog. The brown grass and bare branches still need a season
check. The diagnostic pool is 2,200 MB with used textures resident. High defaults to 800 MB
here. Do a separate budget pass before integration. The 12 FBXs total 497,944 source triangles,
including 32,524 for the eight walkers and 247,968 for the foreground buildings. These figures
exclude the existing street assets and are independent of runtime Nanite triangle selection.

## Measured on 13 December

All 12 layers passed Blender FBX readback. Unreal saved 175 actors and drew 18 of 18
registered groups. The eight Street captures and the two Layout frames used the same starting
camera. The card pair under the selected light returned 0.27035 open and 0.20507 blocked,
a 1.32 ratio within the provisional overcast band. This was measured before extending the
side courts. A distance wedge is still needed. The lighting-only frame in `Buffers` shows
strong occlusion below the trees. The colour buffer shows a dark carriageway as well.

**The match failed.** Eleven groups meet the placement limits. The west slab and east
terrace have overlaps of 0.88 and 0.82 and centre errors of 1.47% and 1.53%. North block,
both footways, garden, crossing, horizon trees and lamps miss. The report also flags known
colours at mask borders. See the engineering handoff. Keep the original report intact.

| Distance | Median linear luminance in concept | In Unreal |
|---|---:|---:|
| Near | 0.1100 | 0.0795 |
| Middle | 0.1308 | 0.0715 |
| Far | 0.2965 | 0.3176 |

All reported land-use shares are inside 10 percentage points. Only the far median is
within 20%. Use `Saved/Court/Fog/Layout/Review` for the measurements. Keep these findings
open through the next capture and independent review. Do not promote the study to Battle.
