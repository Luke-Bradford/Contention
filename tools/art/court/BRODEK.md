# Brodek house · repeat use and local damage

Review the latest captures in `Saved/Art/index.html`. [Brodek in Battle](FIELD.md) covers
the roof and yard tests in a copy of the playable scenario. The isolated maps below use the installed village
house as a control, with the same sky, exposure, camera and neighbouring village models for each
test. The yard is a simplified flat surface. The game cameras are real, but the scene is isolated.
Only the views labelled Battle are captures of the running scenario.

## What to look for

- **Village → Street details → Compare** pairs two households. Both use the very same Shell,
  Pier and Casement mesh assets. One small separate mesh supplies the fittings for each household.
  Inspect the timber slats, hinge hardware, planter brackets, pressed metal roof and drying line.
  **House variations** and **At game height** show those designs with distinct roofs in Battle.
- **Village → Window variation → Compare** isolates a material change on the rebuilt house.
  The original room selection in `tools/unreal/setup_buildings_r20.py` samples a scaled world
  position in centimetres. At 0.8 cells per cm the colour changes every 1.25 cm. The new
  opaque treatment uses stable UVs for curtains, blinds, grime and glass. No runtime dice rolls.
  The plaster and tile stains in this experiment are still shared across households.
- **Fighting → Brodek wall** switches two independent areas on the original north wall. Broken
  glass leaves the sill and upright in place. The deeper opening reveals brick, inner plaster,
  broken wood, a table and a door. The nearby shallow defect leaves the inner wall in place.
  A short-range light inside the room stands in for indirect daylight on every test level.
  Only the last camera, looking down at the table, uses EV 10.1. All other views use EV 12.1.
  **Fighting → House damage** shows the earlier recorded Battle failure where the shell changes.

## Identity and placement

In the 13 December fixed-camera test, these are counts of pixels changing by more than
25 levels in at least one RGB channel from the rebuilt bare house, out of 2,073,600 pixels.
The figures include shadows, lighting changes and renderer noise. They help judge the size
of a visual change and say nothing about how much it costs to draw.

| Household | Wall | House | 40 m | 90 m | 150 m |
|---|---:|---:|---:|---:|---:|
| Green shutters | 251,967 | 57,063 | 7,004 | 1,397 | 486 |
| Workshop | 295,881 | 57,816 | 6,840 | 1,403 | 470 |

At 150 m a full roof and plan variation is more important than an additional fitting.
The shared roof stain and rectangular dark patches beneath the windows remain conspicuous.
They need separate masks tied to tile repairs, sill projection and the actual water paths.
The rebuilt reference with original glazing differs from the installed original at 0.067%
of north wall pixels. Across twelve pane crops the mean absolute difference between
horizontal neighbours falls from 5.56 to 1.03 grey levels with the new glass.

Use the original actor transform for every part. In a dressing workflow save the resolved
household and offsets by persistent map and plot IDs. In this fixture the two study keys are
in `village_fronts.py`. Preserve the original mesh and attach at relative identity. Choose one
set of fittings for a whole address. Do not use the test fittings on the damaged version until
the matching leaves and brackets can be detached by opening.

The building `village_house_1` has a 144 m² stepped footprint. The pivot is the area centroid
(488.66666, 465.66666) in map metres. The shape extends from x 478 to 498 and y 462 to 470.
The local X axis follows map X. UE uses negative map Y and cm. The FBX origin is at grade.
Use the polygon and centroid fields in the record. Deriving a new origin from a centred
bounding rectangle moves the openings away from the original positions.

| Part | North wall position | Alternative parts |
|---|---|---|
| Shell | Entire house except two cutouts | Keep on every test |
| Pier | Edge 2, section 1, ground floor, x 495 | Spalled |
| Casement | Edge 2, section 3, ground floor, x 491, opening 33 | Shards or Breach |
| Sage or Ochre | Fixtures on north elevation | Intact only |

Edge 2 runs from (498, 470) to (486, 470). The six section centres are 2 m apart. The survey
log `Saved/Court/Survey/destruction_b.log` supplies two example marks. A mark or a whole-house
damage state alone does not establish an opening, storey or a physical amount of damage.
Keep the original exterior for unrepresented cases. Do not make a joined sample the global
state mesh. Avoid doubling up the generic overlay at sites with replacements. Verify the parts
as visual-only components without changing collision, visibility or the original sim footprint.

## Channels and assets

- `village_source.py` rebuilds the original Run 20 LOD0 and checks its 23,550 triangles,
  positions, normals, indices, UVs and colour against the GLB before making changes.
  The wing's newer construction metadata differs from the original. Only the main range's
  380 mm masonry is cut. No inference is made about damage layers in the wing.
- `village_sections.py` clips both skins in wall coordinates, retaining interpolated UVs
  across the cuts. `village_parts.py` supplies replacements. The five combined files are
  for verification. The test levels assemble the pieces separately.
- After matching the original source, the FBX export repairs projected UV0 on faces that
  collapse to lines or very thin triangles. It uses the dominant face axis and the original
  physical repeat for the material. The reassembled house repairs 12,238 of 23,690 triangles,
  including edge faces on roof tiles and trim. The importer had reported invalid tangent
  bases. The final import is clean. The readback checks every triangle for a nonzero UV area
  and every pane for the correct seed.
- Metre and opening coordinates stay in UV0 and the building weather atlas in UV1. UV2.x
  is (opening ID + 0.5) / 256 on glazing and 0 elsewhere. For this house the ID is
  16 × wall index + opening index + 1. UV2.y is a stable variation seed per opening.
  Sample it consistently after FBX V conversion. No generated lightmap UVs. The window
  material also has a Household scalar to vary reused assets per placement.
- Use LINEAR vertex colours on the FBX round trip. The initial sRGB export lightened
  the timber. The single-mesh linear control differed from the installed north wall by more
  than 25 levels at 0.023% of pixels, compared with 2.394% on the first sRGB assembly.
  The optional Merged and Srgb maps let the same comparison be repeated on joined meshes.
- `/Game/Bench/Court/Brodek/SM_Brodek_*` assets use the installed
  `/Game/Environment/Buildings/Materials/MI_B_village_house_1_<slot>` instances.
  New glass is a component override. The dirt film samples the local ambientCG CC0
  PaintedPlaster017 roughness through the existing private Proof material library.
  The yard uses existing Court Proof surfaces. No new external models or textures.
- The control, comparison and damage levels all live under
  `/Game/Maps/BenchmarkCourtBrodek*`. Only private output is created. No gameplay content
  is promoted by these tools.

## Rebuild on the art machine

Run from the repository root with the installed Run 20 sources, UE assets, Court Proof
materials and Blender 5.3 available. Override the original source folder with
`CONTENTION_BUILDINGS_R20` when needed. The staging script reads the merged #759 importer
from git into the ignored output folder because this checkout predates it.

```powershell
$blender = 'D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
foreach ($file in 'export_village.py','verify_village.py') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "tools/art/court/$file"
    if ($LASTEXITCODE) { throw $file }
}
python tools/art/court/stage_village.py
if ($LASTEXITCODE) { throw 'Staging failed' }
foreach ($scene in 'Import','Source','Matched','Intact','Sage','Ochre','Both','Glass','Chipped','Open') {
    .\tools\art\court\village.ps1 -Set $scene
}
python tools/art/court/village_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house
```

Respect the shared editor reservation. If busy, resume at the next missing scene after release.
Every new import invalidates all prior captures. The review gate checks logs, image size, age,
camera agreement, materials, change around each site, background drift and window grain.
Close shots are at Epic and 100% screen percentage. `-NoTextureStreaming` is restricted to
these test launches. With streaming on, the same plaster showed different levels of detail
under the upper sills between launches. The results are unsuitable for performance claims.
Passing these checks establishes repeatability and region isolation for these frames. Runtime
selection, damage persistence, performance and Luke's acceptance are separate checks.
