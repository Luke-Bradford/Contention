# Brodek teams, face fit and vehicle options

Open **Saved/Art/index.html**. The **Roster** tab reads a snapshot of
[data/units.csv](../../../data/units.csv), the faction and equipment names
and the [Brodek forces](../../../data/maps/greybox_01/scenario_slice.json).
Choose a faction, filter by category or tick **In Brodek only**. A count is
the number of teams or vehicles in the starting forces. A team view shows
one instance of the type, with the headcount from the unit row.

The catalogue has 102 entries including 44 infantry and crew rows, 52
ground vehicles and six UAVs. The battle uses ten types on each side.
[Motorpool](MOTORPOOL.md) supplies the 52 ground vehicle studies in Roster.
Depot supplies the 12 Brodek teams. The remaining 32 infantry and crew
rows and six UAVs have data only in this review.

| In Brodek | ADC | EDP |
|---|---|---|
| Rifle | Rifle Squad · 9 | Motor Rifle Squad · 8 |
| MG | Weapons Team · 3 | Machine Gun Team · 3 |
| Anti-armour | Anti-Armour Team · 3 | Anti-Tank Team · 3 |
| Recon | Pathfinder Team · 4 | Scout Team · 4 |
| Mortar | Guided Mortar Section · 4 | Heavy Mortar Section · 4 |
| Engineers | Combat Engineer Section · 8 | Sapper Section · 7 |
| Light vehicle | Vigil | Lisan |
| APC | Bulwark | Sevrin |
| IFV | Warden | Drovna |
| Tank | Ardent | TK-9 Kordan |

**Infantry → Face and helmet fit → Compare** pairs the [previous rigs](COLUMN.md)
with the revised geometry. **Shape** and **Profile** keep the same new shell
on both versions. The grey surfaces exposed the original headset spreading
into the cheek, a horizontal ridge across the covered noses, and abrupt
steps from mouth to chin. [The mesh pass](depot_parts.py) fits the eye
socket, nose, lips, jaw and cheeks independently, relaxes the seams and
fits the new shell, earpieces and visor to the head bone. The skin and
mask come from the earlier bake. Lips and eyelids still rely on texture,
and the lower scarf stretches in profile. Faces have no expression rig.

**Battle teams** shows all twelve groups. [The cast](depot_people.py)
reuses three faces per faction and the original 15-bone bodies. Equipment
labels describe game data. The project’s existing R15 fictional rifle,
gunner and launcher props stand in for multiple named items. Mortar scenes
have a single static crew prop. The engineering and recon equipment is
illustrative. Hand contact, kneeling folds, repeated chest layouts and
crew animation are open for review.

The previous eight vehicles remain archived in Depot. The current
[Motorpool](MOTORPOOL.md) supersedes their gallery card. Each archived pack has its own
mesh in the packed Blender scene. [The fleet script](depot_fleet.py)
reuses the eight original R13 intact chassis, material atlases and
markings. It adds contact points for the packs and a Blender weathering
layer. The two factions share underlying hull families. The radio and
cargo are visual options only. The older **Field transports** clips have
their own chassis. These eight have no separate driving clips or runtime
upgrade logic. Unreal integration, movement, cost and visual acceptance
remain open.

## Crew zoom

**Infantry → Crew zoom** uses the [RTS camera settings](../../../Config/DefaultGame.ini)
and the log-height smoothstep in [PitchForHeight](../../../Source/Contention/Private/ContentionCameraSettings.cpp).
The [render script](depot_zoom.py) reopens the two MG teams and two mortar
sections. The four teams stand on a flat road for comparison. The side
view rotates each group 60 degrees. All views use a 50-degree horizontal
field of view. Open the local PNG files at 100% to avoid gallery scaling.

| View | Height above focus | 1.8 m figure at centre | File |
|---|---:|---:|---|
| Closest | 12 m | 132 px | zoom-close.png |
| Side view | 12 m | 132 px | zoom-angle.png |
| Intermediate | 40 m | 47 px | zoom-middle.png |
| Start | 90 m | 21 px | zoom-start.png |
| 4K centre crop | 12 m | 265 px | zoom-detail.png |

The 4K view retains the central 1920 by 1080 pixels of a 3840 by 2160
render, with no enlargement. The rest are full 1080p frames. The pixel
counts use perspective projection at the centre of the frame.

**Review is open.** The 12 m view exposes the smooth, dark props, weak
hand contact and repeated postures. The soldiers appear posed around
the equipment. At 40 m the repeated poses remain visible. At 90 m the
uniform colours separate, but the view cannot establish close realism.
These stills use Blender lighting and detailed study meshes. Check moving
crews with the actual Battle lighting and detail switches before acceptance.

## Private files and repeat checks

The images and 22 editable scenes are in `Saved/Court/Field/Depot`.
Crew files use the unit ID. Vehicle scenes end in `-loaded.blend`, with
matching base, cargo, radio and loaded photos. The portraits use
`adc-shells.blend` and `edp-shells.blend`. Rebuild after Column with
the project R13 and R15 packs under `D:/Contention/work`. Original
surface and lighting provenance follows [Patrol](PATROL.md).

Run from the checkout in PowerShell. The close comparison deliberately
uses the new helmet on both geometry checks. The earlier full portraits
use the unmodified Column rigs.

```powershell
$art = 'tools/art/court'
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
function Invoke-DepotStudy($stage, $options) {
    & $blender -b --factory-startup --python-exit-code 1 -P "$art/depot_$stage.py" -- @options
    if ($LASTEXITCODE) { throw $stage }
}
Invoke-DepotStudy people @('--baseline')
Invoke-DepotStudy people @()
Invoke-DepotStudy faces @('--original','initial-quarter')
Invoke-DepotStudy faces @('--original','--side','initial')
Invoke-DepotStudy faces @('revised')
Invoke-DepotStudy faces @('--side','profile')
Invoke-DepotStudy people @('--units')
Invoke-DepotStudy fleet @()
Invoke-DepotStudy check @()
Invoke-DepotStudy zoom @()
python "$art/depot_gallery.py"
python -m unittest discover -s $art -p test_depot.py
node "$art/check_prototype.cjs"
```

The browser check uses the local Playwright package and Edge. The
[scene check](depot_check.py) reopens each packed file, counts rigs,
checks helmet binding, equipment presence, sole height and packed
textures, and fingerprints the scene. The kneeling pose solver also
checks contact at the knee and both boots when creating the scene.
[Publication](depot_gallery.py) verifies the saved hashes and four
distinct views per vehicle before replacing the local review.
