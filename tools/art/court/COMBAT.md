# Battle art handoff

For the separate heavy shell smoke trial see [BILLOW.md](BILLOW.md).
It leaves this Combat package and its manifest unchanged.

For the separate #904 crew MG pulse, tracer and sound package see
[MG_BURST.md](MG_BURST.md). It has its own frame selection and import.

Use `Saved/Court/Combat/Import/combat.json` for the local package. It indexes
the six clips, texture hashes, scale ranges and relative FBX paths. Every
mesh has a same-stem JSON record with Blender-space bounds, material slots,
a triangle count, mesh hash and placement data. The binaries, source scenes,
gas caches and preview images stay on the art machine.

## Playback for the Unreal lane

Run [combat_import.py](combat_import.py) in an Unreal editor Python
commandlet with the shared importer installed. It uses the project at
`/Game/Bench/Court/Combat` for staging, reads the index and checks the
source hashes before import. Textures are named T_ followed by the PNG
stem. Meshes go into Craters, Debris, Sections and Vehicles, with Nanite
enabled for Vehicles. The importer writes an import report beside the
Import directory. It creates no level actors or gameplay events.

* `CONTENTION_COMBAT` can point to the absolute Import folder in the art
  checkout. `CONTENTION_IMPORTER` can point to another checkout's
  tools/unreal folder containing asset_import.py and asset_import_rules.py.
* `CONTENTION_GROUPS` optionally restricts import to comma-separated
  group names, including Textures. `CONTENTION_EXAMPLES` optionally lists
  specific SM_ names. Filtered reports have a _selection suffix.
* Each 2048 square PNG contains 64 tiles of 256 pixels, top-left first,
  left to right. Use straight alpha and a ground pivot of (0.5, 0.9609375).
  Clamp UVs within each tile. Inspect mip bleed at distance. Play through
  frame 63 once, except for fire_loop.

| Clip | Seconds | RGB | Extra channels |
| --- | ---: | --- | --- |
| fireball | 0.5 | Linear, emissive | Alpha coverage |
| dirt_column | 1.5 | sRGB | _normal RGB, linear, decode as 2 × RGB − 1 |
| smoke_heavy | 8 | sRGB fallback | _rlt and _bbf |
| smoke_light | 6 | sRGB fallback | _rlt and _bbf |
| dust_burst | 2 | sRGB | Alpha coverage |
| fire_loop | 2 | Linear, emissive | Alpha coverage |

The smoke pair stores linear light responses to right, left and top in
_rlt, then bottom, back and front in _bbf. Each auxiliary atlas repeats
the colour atlas opacity in alpha. Use a single copy of the opacity. The
fallback colour already includes illustrative lighting. The loop blends
its tail in premultiplied space before returning to straight alpha.
Use the brief's small, medium and large visual height ranges in the index.

## Placement

Blender metres (x, y, z) become UE centimetres (100x, −100y, 100z).

* Place each crater at grade and pair it with the corresponding soil and
  scorch textures at decal_size_m. The named rim diameters are 1, 2.5 and
  5 m. Spoil extends outside the rim. The scorch mask keeps the core dark
  where intact ground obscures the negative geometry. These meshes do not
  dig the terrain.
* The 15 loose pieces have individual local pivots. The families are clod,
  brick, tile, timber and panel. Physics, lifetimes and collision are engine
  choices.
* `vehicles.json` maps the 52 authored exteriors to burnt, plus turret_off
  and detached for the 20 exteriors with a separate authored pivot hierarchy.
  Read attach_m.fire, attach_m.smoke and attach_m.hatches from the body
  record. The last is a list of two to four local XYZ points in metres.
  Use the anchors for the visible body state. A named closed hatch is
  preferred. The other points are visual stand-ins on upper panels,
  including vehicles with a combined cab and chassis. The detached
  piece is centred in its own bounds. Its mount_m matches separation_m in
  the matching body record. These are offsets, not world positions.
* Use the construction key and state to select each of the 39 damage pieces.
  Walls run from the bottom corner along +X with the outside towards −Y.
  Each bay is 2 m wide and 3.5 m high except the 1.2 m garden fence.
  Roofs sit at the top of the wall, spanning +X, +Y from the near corner
  of a 2 m cell. Put collapse shapes at the ground corner of the cell.
  Use the building transform once. Suppress the corresponding intact piece.

## Rebuild

Use Blender 5.3 with OpenVDB and NumPy for the bake and CPU renderer. The
regular Python checks need Python 3.11+, NumPy and Pillow. Run from the repo
root. In PowerShell set the script directory and requested clips first.

```powershell
$art = 'tools/art/court'
$clips = 'fireball','dirt_column','smoke_heavy','smoke_light','dust_burst','fire_loop'
blender -b -t 8 --factory-startup --python-exit-code 1 -P "$art/combat_bake.py" -- 144 @clips
blender -b -t 8 --factory-startup --python-exit-code 1 -P "$art/combat_atlas.py" -- 144 @clips
blender -b --factory-startup --python-exit-code 1 -P "$art/combat_damage.py"
blender -b --factory-startup --python-exit-code 1 -P "$art/combat_wrecks.py" --
python "$art/combat_package.py"
python -m unittest discover -s $art -p "test_combat*.py"
blender -b -t 8 --factory-startup --python-exit-code 1 -P "$art/combat_study.py"
```

The first three Blender jobs can run without any vehicle source files.
For the fourth, use the existing Motorpool Yard directory under
`Saved/Court/Field/Motorpool/Yard` or set `CONTENTION_MOTORPOOL` to that
directory. It must contain all 52 named Blender scenes and edp63-scene.blend.
Targeted rebuilds accept specific vehicle keys after `--`. Use the complete
run to generate the roster index. Rerun the packager after any asset change.

Check the local player at `Saved/Court/Combat/index.html` and the CPU
stills in Review. The 150 m still uses the game's camera bands and a
low-angle sun, on a Blender ground plane. The deciding test is playback
in the fixed Battle shots under the game's light, exposure and mip settings.
The art staging materials use vertex paint. They still need a close-range
check beside the live vehicles and intact building finishes.

## Vehicle effects supplement (#907)

Run `python tools/art/court/combat_vehicle_fx.py` to build
`Saved/Court/Combat/Kills`. Open index.html for the three clips and use
kills.json for durations, flags, textures and SHA-256 hashes. Use the same
straight-alpha 8 × 8 layout, 256 px tiles, upward axis and (0.5, 0.9609375)
pivot as Followup. The 0.15 s penetration sprite and 1.75 s interior_glow
loop use linear emissive. The 6.5 s smoulder_loop uses sRGB and can repeat
for minutes. Use wreck_scorch.png separately as a 1024 square, centred
sRGB decal with straight alpha. The review player shows stored colours.

For existing exports, preserve the FBXs using the metadata-only mode.
From the repo root, with CONTENTION_MOTORPOOL pointing to the authored
Yard directory when using a different checkout, run the following command.

```powershell
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/combat_wrecks.py -- --sockets-only Saved/Court/Combat/Import
```

It checks the body FBX digests and old anchors before publishing any
sidecars. The refresh stages the complete Vehicles directory, then
renames the previous directory to Vehicles.previous-<id> and puts the
new one in its place. Run while the importer is idle. If interrupted
between renames and Vehicles is absent, restore that previous directory.
Keep the existing vehicles.json and combat.json indices. A failed rollback
reports both errors and the recovery path. After a successful import,
verify the new sidecars and retire redundant backups. Preserve a backup
until the importer has confirmed the replacement.
