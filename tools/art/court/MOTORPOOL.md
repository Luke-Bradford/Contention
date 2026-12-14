# Faction vehicles

Open **Saved/Art/index.html → Vehicles**. Select a faction or
browse the current 52 exteriors. The [showcase](showcase.py) selects the
latest field image where available. The remaining notes describe the
local production studies and their historical comparison names.

In the local [Yard](../../../Saved/Court/Field/Motorpool/Yard), open
**compare.png** to see the concept, previous model and revision together.
**field.png** puts the eight new field views on one page.

**EDP 63 → Compare** in Field pairs
the original concept with the [editable Blender model](edp63.py) on
an empty autumn backdrop. Profile pairs the model with the side and
overhead sheet. The [field scene](edp63_photo.py) uses a closed hatch.
The surface colours include shading from the sheet. **Tank studies**
shows the geometry in grey, the crew and the painted models on the road.
**Tank revisions → Compare** pairs the current ADC and EDP studies with
the preceding models at the same camera angle.

In **Vehicle studies**, inspect the ADC Packhorse from
the rear, switch to Cab, then Grey model. The grey render uses a neutral
material across the scene, including opaque windows. Design sheet shows
the generated elevations used for [the ADC truck](haul.py). The EDP cab
sits behind a long bonnet and has a curved pressed roof. Boarding and
Passengers show the carriers with their rear ramps down.

Choose **Compare factions** for matched pairs of trucks, carriers and
tanks on the same road. ADC is on the left in all three pictures.

Choose **Earlier and rebuilt → Compare** for side-by-side views of the
two cargo trucks, two tanks and two carriers. The earlier bodies have
their packs hidden. Framing, lighting and surface finish also changed.

**Watch full turn** compares the two tank silhouettes from above.
**Watch truck** follows the laden Packhorse as it starts and brakes.
**Browse six factions** opens the lineups at the same scale. Pick a
faction and open its individual vehicles for additional views. In Roster,
the rebuilt tank rows include the closed hatch, crew, rear view, quarter
turn and unpainted geometry. The two trucks can be viewed empty.

## What changed

Each entry includes the concept crop, a short critique and the current
render. Compare them with the saved previous exterior. The [concept log](fleet_art.json)
records ten new sheets, the finish atlas and the review notes, including
the EDP 63. [The layout file](fleet_design.py) maps each note to a model
in reading order. The drawings are suggestions. In particular, overlapping
dishes, floating shapes, loose canvas and ladders across openings were
rejected. Support trucks are shown closed for travel. All 52 omit the old
universal packs. [Earlier checks](yard_audit.py) found visible intersections
on both lead tanks with those packs.

The latest pass revises 49 exteriors. Three earlier models remain for comparison.

| Current studies | Count | Scope |
|---|---:|---|
| Patrol, freight and support vehicles | 23 | [Rebuilt cabs](fleet_cab.py), including an open frame. Enclosed cabs have shaped pillars, inset panes, seals, seats and wipers. |
| Tracked and wheeled vehicles | 23 | Reworked [upper contours](fleet_crown.py), [deck surfaces](fleet_deck.py) and [weathering](fleet_finish.py). Sixteen have new rotating silhouettes and tapered props. |
| ADC and EDP wheeled carriers | 2 | Retained the passenger compartments and revised the roof, paint and glazing. |
| ADC Ardent | 1 | Revised the barrel silhouette and its join to the existing turret. |
| ADC Packhorse, EDP cargo truck and EDP 63 | 3 | Retained from the previous pass. Their roster comparisons reach back one additional pass. |

[The roster](yard_data.py) covers 35 wheeled and 17 tracked entries.
The appearance studies do not set crew numbers or game equipment.
The figures use posed meshes from Depot. The tank hatch figures show the
visible upper body only. All twelve carriers have a rear compartment and two ramp poses.
Only the two lead cargo trucks have detailed occupied cabs. The tank has no full interior or animated crew.

## What to judge

- **Silhouette and depth.** In the close views check the wheel openings,
  hinges, steps, raised fabric, seams and the space between the cab and
  bed. Some shading and small details come from the concept sheets.
  The patrol side glass is dark, several support bodies share a cab,
  and some cargo forms and skirt panels are still very regular.
  Watch the canvas seams in the rear view. The EDP canvas folds repeat
  and the broad, flat sides of the carriers are still simplified.
- **Motion.** The [readback test](yard_check.py) checks 20 rotating groups
  at one-degree intervals against visible fixed geometry. The tank figure
  moves with its group. The clip shows the two lead tanks over 144 frames
  at 24 fps. Other vehicles without pivots are static exterior studies.
- **Passenger access.** The [door test](fleet_fit.py) uses the width and
  height of two crouching Depot figures. Each of twelve open ramps has 943
  probes through the doorway against the shell and ramp. The scenes have
  four seated figures each. The test covers the sill opening in this pose.
  Interior walking, boarding and moving crew still need an animation pass.
- **Weight.** The loaded Packhorse rises 1.11° and dips 1.42° on a
  staged flat road. Its test checks tyre contact and horizontal arch
  clearance each frame. Steering, terrain and track animation are open.
- **Distance.** Vehicle zoom uses the game camera settings at 12, 40
  and 90 m. The patrol car and tank are easier to distinguish than the
  middle vehicles in each row. Shared bodies still read alike at distance.
  These full-detail renders use Blender lighting. Check lower detail
  levels, cost and actual movement after visual acceptance and integration.

## Rebuild locally

Use the Depot and Column sources, R13 work folder, local CC0 road and
lighting, and Blender 5.3. Preserve the original 41 donor scenes and
base renders in `Saved/Court/Field/Motorpool`. Keep the original
[panel atlas](pool_panels.json) there and both the [surface sheet](yard_finish.json)
and [three-view truck sheet](haul_source.json) in the **Yard** subdirectory.
The second supplies the ADC truck surfaces and shared tyre texture.
Keep the [tank textures](tank_source.json) and [EDP artwork](edp63_source.json)
in Yard too. The manifests record the prompts, filenames and checksums.
The three comparison stills in `Yard/FirstPass` preserve the previous
ADC and EDP front quarters and the pair. Keep the 52 previous scenes and renders
in `Yard/Proof63`, the 52 scenes and base renders immediately before this
revision in `Yard/Fleet01`, and the concept PNGs and paint atlas in Yard.
New models, frames and clips stay in Yard.

The [museum photographs](https://www.wheelsandco.fr/20140826tank_museum_bovington.php)
and [outdoor profile](https://defence-network.com/kampfpanzer-altay-tuerkei-kettenfahrzeuge/)
served as visual references only.

```powershell
$art = 'tools/art/court'
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
function Invoke-VehicleStudy($stage, $options) {
    & $blender -b --factory-startup --python-exit-code 1 -P "$art/$stage.py" -- @options
    if ($LASTEXITCODE) { throw $stage }
}
Invoke-VehicleStudy pool_render @()
Invoke-VehicleStudy pool_drive @('--movie')
Invoke-VehicleStudy yard_check @()
Invoke-VehicleStudy fleet_fit @()
Invoke-VehicleStudy yard_review @()
Invoke-VehicleStudy fleet_camera @()
Invoke-VehicleStudy edp63_photo @()
Invoke-VehicleStudy yard_review @('--motion')
python "$art/pool_gallery.py"
python -m unittest discover -s $art -p test_pool.py
node "$art/fleet_proof.cjs"
# Publish the map review before checking the combined gallery.
python "$art/brodek_demo.py"
node "$art/check_prototype.cjs"
```

The gallery checks packed scene hashes, camera and roster inputs,
112 individual views, six lineups, three matched pairs, three zoom renders,
eight tank studies, the EDP 63 field render, eight painted and eight grey
field views and both clips. Use the local Playwright package and Edge to check the
gallery from disk. See [Brodek](BRODEK_DEMO.md) for the map prerequisites.
