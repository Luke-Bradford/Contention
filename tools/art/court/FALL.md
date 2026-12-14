# The house beside the car after damage

Open **Saved/Art/index.html → Fighting → Compare**. The two views use the
same plot, sky, cameras and revised intact house. **Fallback** runs with the
four state meshes absent. **Modelled** adds those four assets. Both are
development builds on a private copy of Battle. **Village under fire** is
the separate gameplay recording.

- Start on **Structural** at 40 m. Watch the roof and lower wing, then
  try **Partial collapse**. **Back to structural** and **Reset** revisit
  earlier states in the same session.
- **Damage up close** shows the doorway and the corner. Follow the pot on
  the upper sill, the shutter pair on the gable and the fallen frame.
- **Damage at distance** covers 150 and 90 m. **Damage in sun** repeats
  the 40 m view in low sun.

## What changes

The site is `village_house_4`, building index 7 in the frozen Brodek map.
The surveyed centre is (535.33331, 472.33334) m. The profile comes from
the [house survey](ROSE.md). Its fibre cement on timber replaces the clay
roof of the earlier art study. The walls retain the original openings,
joinery, rain masks and [planting](BLOOM.md). The upper room at the
front corner fails first. The rear wing holds until the last state.

| State | Mesh suffix | Glazed openings | Planted sills | Source triangles | Unreal fallback triangles |
|---|---|---:|---:|---:|---:|
| Intact | base | 29 | 3 | 140,691 | 21,888 |
| Light | `_s1` | 27 | 2 | 153,441 | 24,526 |
| Structural | `_s2` | 22 | 0 | 140,728 | 25,770 |
| Partial collapse | `_s3` | 15 | 0 | 149,974 | 38,130 |
| Ruin | `_s4` | 0 | 0 | 107,190 | 40,153 |

Here Unreal fallback triangles refer to simplified geometry inside a
Nanite mesh. The page's **Fallback** button shows the game drawing the
building without dedicated damage meshes.

The [walls](fall_walls.py) follow masonry courses and use the surveyed
thicknesses. [Roofing](fall_roof.py) follows the ridge sag. The
[battens and stains](fall_sheets.py) follow the actual sheet pitches.
A repaired panel, the shadow of water below a chimney and each window's
room seed remain at the same address. Choices for a new plot should be
made once per feature, as in the [nine-house study](BANK.md).
[Debris](fall_pile.py) sits on shaped piles at ground or floor level.
The upper room carries fragments of the roof and loose joists.
**Corner · Light** shows the [chipped finish](fall_render.py) recessed
32 mm to expose masonry, with an angled edge of mortar. **Corner · Partial
collapse** reveals a [painted landing](fall_rooms.py), doorway, split
floorboards and radiator. The wall crest still looks too regular.

## Reproduce the comparison

Use an independent project and a matching editor. The capture holds the
shared editor reservation for one operation at a time. The build used the
existing editor for revision `4ccb959495ff60119dc5a1f8b0e38ceaeea470f6`.
The [pin check](fall_runtime.py) compares the game and capture contract
against the earlier private trial. It copies the compiled modules and
configuration only into the new project. A different build requires
review and both captures again. The original worktree may have been
retired. The retained project holds its own copy.

For a fresh `Saved/Court/Field/Fall/Mortar` directory, start from the
checked [garden level](FRONTAGE.md) and the checked Rose importer.
Keep this sequence in order. The control must run before the four
additional packages exist.

```powershell
python tools/art/court/fall_project.py --copy
python tools/art/court/fall_runtime.py --retained D:/UE/5.8
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python tools/art/court/fall_export.py --
.\tools\art\court\fall.ps1 -Mode Base
.\tools\art\court\fall.ps1 -Mode Control
.\tools\art\court\fall.ps1 -Mode Stages
.\tools\art\court\fall.ps1 -Mode Models
```

For the existing completed capture, verify the files directly. Only
the registry command needs the matching editor. The [page
rebuild](ROSE.md) includes `--fall`.

```powershell
python tools/art/court/fall_check.py
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python tools/art/court/fall_shading.py --
.\tools\art\court\fall_read.ps1
python tools/art/court/fall_handoff.py
```

The [comparison](fall_check.py) checks the two sets of 40 captures, the
sequence 0, 1, 2, 3, 4, 2, −1, the selected model for each state, the
camera readbacks and the two light rigs. Each run uses 1920 × 1080 at
100% resolution, scalability 2 and a 60 fps cap. All five states have
six views. The two return visits repeat five overcast views. The page
uses 32 pairs. The remaining eight pairs check return visits. The test
counts pixels where any RGB channel changes by more than 22 levels at
the same camera. Close views include moving scenery.

Across both sweeps, revisiting structural and intact at game height
changed at most 55 pixels per frame by that measure. At 150 m the two
structural views differed by 22,952 pixels, against 26 in the intact
comparison. The close cameras showed up to 34,800 changed pixels on
return. They should be judged visually.

The two runs averaged 51.1 and 37.0 fps with the cap.
Other local work overlapped the captures. These timings do not isolate
model cost. Repeat on an idle machine in alternating order without the cap.

## Handoff and limits

The private test bundle lives at
`Saved/Court/Field/Fall/Mortar/village_house_4.zip`. The registry walk
lists nine materials and 26 textures for the five saved meshes. The bundle
includes the FBXs, their JSON records, Unreal packages and a manifest
with SHA-256 hashes. Extract into a separate staging directory. Never
unpack over someone's checkout. Treat the material paths under
`/Game/Bench` as development references. Keep the private content out
of public commits.

All five meshes share explicit `Footprint_Min` and `Footprint_Max`
sockets at (−933.3313, −366.66565, 0) and (1066.6687, 433.33435, 0)
in centimetres. A centred 20 × 8 m box would shift both corners.
The [handoff](../../../docs/art/claude-brief.md) covers the engine checks.

## Shading and open checks

The [exporter](fall_export.py) now shortens long bevels and checks the
surface directions before and after FBX readback. All five passed that
check in Blender. Unreal still warned of degenerate tangents on the intact
mesh and near-zero tangents on the light state. Both had short bi-normals.
The other three imports were quiet. Check how Unreal builds its surface
directions and preserves UV precision before accepting the meshes.

The independent Timber project uses an [authored lower-detail mesh](fall_proxy.py)
with 18,624 triangles. The [editor test](fall_pair.py) attached the 140,691
triangle version as its Nanite source. A separate editor process reopened
the saved asset, checked the triangle count, materials, footprint sockets,
29 opening IDs and room seeds. The tangent warnings appeared even on import
of the lower-detail version alone. Keep this experiment out of the handoff.
Use `fall_read.ps1 -Mode Reopen` to repeat the readback.

The [six intact Battle views](fall_timber.ps1) use the same game settings
and cameras as the opening sequence of Models. Run
`python tools/art/court/fall_timber.py Compare` to verify them. The counts
above the 22-level threshold were 18 at 150 m, 60 at 90 m, 31 at 40 m,
431 from the street, 257 at the corner and 52 at 40 m in low sun. The
paired asset retained its colour, planters and joinery in the close view.
This tests normal Nanite rendering with the new fallback attached. A
separate run must force fallback rendering to judge the reduced mesh
directly. No performance or shadow improvement is established.

The state command chooses a complete house. This gives one fixed damage
path. A location-aware event still needs a section, height and persisted
state. Check retained overlays, removal of external wires and garden
props, reload, package inclusion and uncapped cost with Claude. The
standing walls can still look too regular, the rooms are sparsely
furnished and the loose debris has no motion. Keep this house under
review before extending it to other addresses.
