# Brodek in Battle

Open `Saved/Art/index.html` and choose **Village**. The first entries use a private copy
of the playable Battle scenario. A camera comparison is possible because the run starts from
the same saved inputs each time. The original game packages in this checkout stay in place.

- **House variations** shows two possible treatments for the same address. Each runs separately.
  The shade views include the installed house in the same yard. Try sun, shade and cloud.
- **Street details** puts the camera by the windows, downpipe and side door. The older workshop
  shows more missing plaster. Both buildings use the same surveyed wall and opening locations.
- **Garage variations** shows the actual two garages selected in a single Battle run. The road
  view gives their positions and shows the gaps in the paths to their doors.
- **At game height** shows the pair from the real 40, 90 and 150 m cameras. Look at how much
  the dormer silhouette survives after the shutters and window boxes merge into shadow.
- **Roof details** looks across the front and rear slopes. The lighter replacement tiles belong
  near a stack or repair, with occasional isolated replacements elsewhere.
- **Village yards** shows two garages on the same map. Compare puts the east garage beside
  its original placeholder. The smaller timber buildings use the existing map cells.

## What varies

The engine already uses the feature ID and the dressing plan seed to choose yard props.
It reads consecutive suffixes from zero through seven and stops at the first missing model.
For the two garages the 32-bit hashes are 1,927,569,671 and 3,578,778,613. Two choices give
both addresses index 1. Three choices give 2 and 1. The two privies would also collide with
only two choices. Changing a family count can change old assignments. Record the choice if
a saved game must retain its appearance.

| Feature | Mesh suffix | Visual distinction |
|---|---|---|
| garage_w1 | garage_2 | Faded green doors and two high side lights |
| garage_e1 | garage_1 | Rust red cross-braced doors, one side light and a different roof repair |
| privy_w1 | privy_1 | Wider door, shorter sides and lighter boards |
| privy_e3 | privy_2 | Narrower front and larch cladding |
| hen_house_w3 | hen_house_0 | Raised timber coop and wire enclosure |
| lean_to_e4 | lean_to_0 | Open posts, sheet roof, boards and mower |

The model set contains eight original meshes. Only six of them are selected by this plan.
These names follow `/Game/Environment/Dressing/Meshes/SM_prop_<suffix>`.
The material instances carry individual weather masks. The texture channels hold occlusion,
worn edges and dirt. Timber, plaster, brick, asphalt, concrete and metal use the same private
CC0 ambientCG maps and provenance as [the street proof](PROOF.md). The main materials
support instanced meshes. The game still fits plan cells and applies its usual facing.

The house is a separate experiment. `village_house_1` in the installed game has one dedicated
mesh path. Two imports take turns at that path in the copy. The engine does not pick a roof
variant at runtime. Both use the [same verified survey](BRODEK.md). They retain the 9 m
ridge, lower wing and the original map pivot at (488.66666, 465.66666) m. Each removes
10,080 triangles of older tile detail, keeps the bed and caps, and adds 2,398 shaped pans.
The roof colours come from a deterministic sequence for each of these two designs.
Brick vents, roof lights and dormers vary in number or position between designs.
The two short gables accompany the green shutters. A long six-light dormer accompanies
the workshop. Its hood projects 29.35 cm past the previous outer bound. The footprint stays
fixed. These are exterior models. There are no new game rooms or gameplay openings.

The three UV layers carry metric surface coordinates, ageing and opening identity. Shifting
the first layer by whole repeats keeps fine bevels distinct at half precision. The glass
uses the existing Brodek instances. The long dormer's pantile shader modulates the vertex
tint with a roughness scan. The private project uses `/Game/Bench/Field` for the extra materials.

## Weathering at one address

An interior surface shared part of the old UV1 chart. At station 4.42 m on the front
wall the position used to compute rain moved from local y = 4.333 m to 3.6 m above
the room and the normal reversed. The result was a visible horizontal cut through
four dirt streaks. `render_survey.py` checks the eight exterior charts against the
source mesh. `wall_weather.py` shades each chart directly from its own wall coordinates.
It traces the gable, outlets and actual openings. No room geometry competes for a pixel.
At the four original crossings, 4 cm apart vertically, the largest change in the dirt
mask fell from 70.2 to 3.53 percentage points. Judge the visual effect separately.

The address, finish, elevation and opening coordinates seed independent patterns. Changing
one window leaves the other drip paths alone. `Rain` carries silt, organic staining and trim.
`Coat` carries lime ageing, loss down to the scratch coat and exposed brick. Each 4096 × 2048
image covers the upper half of the existing UV1 layout. The shader uses the original metric
tangents for fine plaster relief. Painted timber mixes the authored board colours with a wood
scan and wall moisture. On the twin dormers the pan colour responds to continuous staining
across multiple courses and the vertex colour distinguishes newer replacements. The shared
game materials and their ageing generator remain untouched.

## Workshop damage

`field_states.py` builds two complete variants of the Granary mesh. Both use the same
19 material slots as the intact house. The first model has chipped masonry and glass remnants.
The second keeps the chipped pier and opens the room. It drops all 480 triangles of the
hood attached to the missing section. Blender compares 52,754 triangles on the upper and
rear parts and 41,896 roof triangles, counting overlaps between these sets. The comparison
includes coordinates, vertex tint, material index and all three UVs. Check the protected
geometry and the original survey again whenever the plan changes.

The trial loads `SM_village_house_1_s1` and `SM_village_house_1_s2` through the existing
authored-state lookup. A display override selects 0, 1, 2, 1 and finally −1 to restore the
simulation's own state. Each stage has a wall view, a yard view and the 40 m camera.
The override never selects a point of impact. The openings are fixed in the art. Identifying
the affected section, keeping other damage and applying the correct attachments in live play
remain separate integration work.

In a cold run the first wall shot lacked the shadows beneath the workshop canopy and sills.
The two captures of the intact room differed on 10.68% of pixels at a threshold of 25 in any
8-bit channel. The corresponding 40 m views differed on only 0.03%. Start the wall, yard and
game cameras in sequence before the first comparison. The validator reads back all five stages,
checks the commands and projects the pier, room and intervening wall into both wider views.
It rejects a missing change or a failed return. The camera preparation is for repeatable
measurement. Keep a separate cold-start check before accepting the in-game result.

The prepared run passed all 15 captures. At 40 m the first change affected 544 pixels of
the pier sample, 93 of the window and zero of the plaster sample between them. The second
change affected 2,619 pixels of the window and zero in the other two samples. At the same
threshold both returns left zero changed pixels in these three samples at 40 m and in the
yard. Street-level samples on return differed by at most 0.012%. These checks cover parts
of the wall, so background movement and clouds stay outside the comparison.

## Reproduce on the project machine

Prepare [the base house and importer](BRODEK.md) and the private Court materials first.
The source rebuild checks the Run 20 GLB. Keep the original raw files and derived media
in the private workspace. The isolated project under `Saved/Court/Field/Trial` starts as
a 5,462 MiB copy of the project, game binaries, relevant packages, launcher, data and config.
No links to shared packages are required. Allow extra room for Unreal caches and captures.

```powershell
$art = "tools/art/court"
$blender = "D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
python "$art/field_snapshot.py"
foreach ($name in "field_mesh","field_roof","render_survey","field_states","field_readback") {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "$art/$name.py"
    if ($LASTEXITCODE) { throw $name }
}
python "$art/wall_weather.py"
python "$art/weather_check.py" --diagnose
```

If another lane has rebuilt the shared UE installation, select a checkout whose editor modules
already match it with `python tools/art/court/field_snapshot.py --runtime <checkout>`.
This copies the module pair, manifest, target and DefaultGame.ini into the private project.
Run the whole sequence again when changing builds. The snapshot checks the original data,
source packages, private runtime hashes, project, map and executable before use. It refuses
to proceed when a source has drifted. Start a fresh snapshot for a new baseline.

The December 13 trial uses the #767 checkout's build with the #760 authored-state lookup.
The game DLL SHA-256 begins with `db77b6dfc7da8916`. The binary and settings hashes are in
`Saved/Court/Field/runtime.json`. The HUD is hidden during captures. The scenario data hash
is `0577f7201ec6d7eb`. Use a complete matching binary and settings pair for future runs.

Reserve the editor for one command at a time as in [the handoff](../../../docs/art/claude-brief.md).
Wait for any other editor to finish. Each launcher acquires and releases its own reservation.

```powershell
.\tools\art\court\field.ps1 -Set Stock
.\tools\art\court\field.ps1 -Set Yards -Import
.\tools\art\court\field.ps1 -Set Yards
.\tools\art\court\field.ps1 -Set Loft -Import
.\tools\art\court\field.ps1 -Set Loft -Porch
.\tools\art\court\field.ps1 -Set Loft -Front
.\tools\art\court\field.ps1 -Set Loft
.\tools\art\court\field.ps1 -Set Granary -Import
.\tools\art\court\field.ps1 -Set Granary -Porch
.\tools\art\court\field.ps1 -Set Granary -Front
.\tools\art\court\field.ps1 -Set Granary
.\tools\art\court\field.ps1 -Set Damage -Import
.\tools\art\court\field.ps1 -Set Damage
python tools/art/court/field_check.py
python tools/art/court/damage_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field
```

Stock moves any earlier trial props outside the private Content tree and restores the private
house from the original. Yards adds the eight props with the installed house. Both subsequent
runs use the same yard meshes. Fresh FBX imports avoid inheriting the GLB build settings.
The capture plan uses 46 primary 1920 × 1080 frames, 12 front-lit views, 20 overcast views
and 15 state views, with camera records and logs. Front and Porch reuse the recorded house
package by SHA-256. When loading an earlier private import the launcher returns
the active private package to its previous state afterwards. The two front-lit runs use
the same preset with pitch −25°, yaw 123°, sky 3.8 and a 1.5° source angle. The overcast
pair uses 1,500 lux, pitch −32°, yaw 123°, sky 7, an 8° source angle and EV 11.85.
The game runs in slice with fog of war hidden, low sun at 55,000 lux, sky 3, EV 12 and 100%
screen percentage. Close views use frozen diagnostic cameras. All three height views use
the game camera. The capture launcher caps the frame rate. These runs cannot measure the
cost of rolling this out.

## Outstanding work

The two houses contain 61,390 and 57,930 source triangles with 19 slots apiece. The outbuildings
use 7 to 10 slots each. The lean-to exceeds the 6,000 triangle guide by 376. Consolidate surfaces
and compare timings and memory in an uncapped build before rollout. Unreal reports its own
mesh statistics after Nanite processing. Keep these distinct from the source counts.

The two alternatives still share the same main wall shape, side elevation and plot.
The yard needs worn routes to entrances. Check roof contacts, weathering, wall stains, shading
and foliage intersections at eye level. Review the designs with Luke. Coordinate with Claude
on selection, saved state, changing damage and visibility before touching shared content.
