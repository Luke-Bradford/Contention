# Vehicles after a knockout · #1040

The source is our own run 13 handover, the same unit manifest and GLBs used
by `tools/unreal/vehicle_split.py`. The private release lives beside Combat at
`Saved/Court/Wreck1040/Import`. The SHA-256 of `wrecks.json` is
`46d41b542777818393cb80e9cf1dabe489a48512b155f1b9d58b50f5e9c050b4`.
This file links each part to the input GLB and sidecar. Each sidecar in
turn pins its FBX. Rebuilding can change FBX timestamps and hashes.

## Binding

Use `/Game/Bench/Court/Combat/Wreck13/SM_<unit>_<part>` for the eight
run 13 units. Keep the original Vehicles kit available if a pair is
missing. Retain the unit's last turret yaw relative to its hull.

| Outcome | Hull | Top | Art retained |
| --- | --- | --- | --- |
| Knockout from sound | burnt | seated | Faction paint outside sooted covers |
| Knockout after immobilisation | disabled | disabled_seated | Existing slump, broken running gear and gun pose |
| Brew-up with throw | turret_off | detached | Stripped running gear, torn roof, ash and oxide |

The sim and battle still decide which outcome applies. Each vehicle has
authored damage states. This work does not place damage at a new hit point
or infer a penetration from the model. There is no residue quad, loose
debris mesh or fixed throw position. The battle owns the decal and flight.

Each part has a Turret socket in its own local coordinates. The hull
carries Fire, Smoke and Hatch_N. Blender metres become Unreal cm by
multiplying by (100, -100, 100) before the kit yaw of -90 degrees. For a
seated top, its origin is on the ring. Attach to Turret on the hull and
restore relative yaw once. For a throw the detached origin is at its
bounds centre. Rotate the detached socket offset by the top's starting
world rotation and subtract it from the hull socket's world position.
The sidecar mount and separation describe the unturned pose. The older
Motorpool mount table is specific to that kit.

## Rebuild and verify

Use a new output directory. Blender 5.3 in background mode reads the GLBs,
bakes their original atlas colours with the heat stains and writes one
vertex-colour mesh per piece. Large plates get additional paint samples.
No additional gameplay textures or material slots are needed.

```powershell
$source = 'D:/Contention/work/assets-r13-army'
$out = "$PWD/Saved/Court/Wreck1040/Rebuild"
$flags = @('-b','--factory-startup','--python-exit-code','1','-P')
& $blender @flags tools/art/court/wreck_export.py -- $source $out
& $blender @flags tools/art/court/wreck_fit.py -- $source $out
python -B -m unittest discover -s tools/art/court -p test_wreck_kit.py
```

The fit check reopens the FBXs, checks paint range, and compares knockout
bounds against the matching source assembly before and after immobilisation.
For the stripped pair the FBX check only tests paint range. Their torn
plates, thrown tracks and missing rubber change the silhouette by design.
The six bearings are 0, 29, 90, 135, 180 and 271 degrees. The reference
comparison excludes the source's debris and ground quad. On the first
export the worst ring or extent error was below 0.001 mm. This checks
geometry only. It cannot test barrel elevation driven by the game material.

For an isolated editor pass set `CONTENTION_WRECKS` to the absolute
Import directory and run `tools/art/court/wreck_import.py` with the
PythonScript commandlet. Check for 48 parts. Release the editor lock and
leave the agreed minute between runs. Start a fresh commandlet with
`CONTENTION_WRECK_VERIFY=1` to read back bounds, sockets, material
assignment and Nanite usage. Check the cook separately. Once wired,
check a moving and an immobilised vehicle with the gun across the hull,
a thrown turret and a missing pair in battle at 40 and 150 metres.
