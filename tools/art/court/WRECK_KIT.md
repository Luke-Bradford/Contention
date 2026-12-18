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

## Wreck13 finish · #907 and #916

The Wreck13 paint retains the run 13 camouflage under ash and oxide.
Feeding it directly into the old kit's material made pale wrecks.
`M_Wreck13Char` maps the vertex RGB into the darker burnt range using
a per-channel quadratic. It keeps a small floor for soot, a steeper
slope in the ash, the original roughness and metallic settings and
one material slot. `M_BurntSteel` stays on the older Vehicles kit.
The FBX slot is still named BurntSteel on both kits.

The private delivery `Saved/Court/Char907/Install` holds the one
material and the optional 78 door packages. Check the [79 SHA-256
pins](wreck_char_release.json) from that directory before copying any
files. The original Wreck1040 and Body916 FBXs are unchanged. The
source rebuild below also works without the new binary delivery.

In a private UE 5.8 project put `tools/art/court` on the Python path.
Run these calls on a copy of the Wreck13 install. Retain the original
packages for rollback. Successful calls save the changed packages
one by one. There is no automatic rollback. Upgrade checks the
existing kit before writing. The shared FBX importer also saves
each imported mesh before the local finish and residency checks.

If a material-only save fails, close without saving and restart
the upgrade in a fresh editor process. It accepts a mixture of old
and new bindings, skipping completed meshes. For a failed FBX
import, residency check or socket check, close without saving and
restore the private backup first, or restart in an empty project.
Verify the complete set before promotion.

```python
from pathlib import Path
import wreck_import as wreck

court = Path("D:/Repos/Contention/Saved/Court")
root = court / "Wreck1040/Import"
ash = court / "Body916/Ash"
# Existing 48 pieces. For an empty project use wreck.run(root) instead.
wreck.run(root, upgrade=True)
wreck.run(root, doors=ash)     # Optional. Adds the split light vehicle kit.
```

For a prebuilt install, copy the pinned files under their listed
Content paths in your own project while the editor is closed. Then
run just the 48-piece upgrade (or import) and verify the panel kit
after restart. Skip the optional panel import in this case.

The light vehicle bodies and split carriers also get a minimum Nanite
residency target of 256 KiB each. The first visible shape can otherwise
lose detail around the doors. This is a 3 MiB target across twelve
distinct meshes, shared by repeated vehicles. Higher settings stay in
place. Check actual memory and streaming with the Unreal lane.

Upgrade checks all 48 paths, bounds, slots, Nanite use, current
material paths and sockets before changing a mesh. It accepts both
the legacy and corrected materials so a repeat can finish a partial
update. The [builder](wreck_char.py) validates the graph when reusing
the corrected material. It refuses to replace an unexpected graph.
Upgrade needs the handoff records and their FBXs. It reimports
only light vehicle bodies below the residency target (six on the
original install). A settings-only rebuild changed the reported
bounds on the ADC body. Importing the same FBX preserves the
authored measurements. The other pieces take a material change
only. The optional [door pass](DOORS.md) uses the same finish and
needs the corrected Wreck13 meshes first.

Restart on an empty untitled level for verification. Repeat the
import statements and path definitions above. Omit `doors=ash` and
the probe for a base-only install.

```python
wreck.run(root, verify=True, doors=ash)
import wreck_probe
wreck_probe.run()
```

Run with Editor Scripting Utilities and commandlet rendering enabled
(D3D12, SM6) for the private check. It uses a 320 × 256 crop at
1920-wide pixel scale and 50° horizontal FOV. Each view compares
an unsplit wreck against a carrier and four whole panels. Then
one panel changes to broken glass, bent metal and missing. The
camera leaves and returns before the panel resets. The test rejects
a missing response, drift on return or reset, or less than 90%
silhouette intersection over union against the matching unsplit
wreck. It exercises visibility and fit on two sides of the model.
Actual damage events and loose door motion need the battle.

Set mode flags to `1` or `0` only. Invalid values stop the script
before an accidental import can replace the kit.
For the commandlet entry point use `CONTENTION_WRECK_UPGRADE=1`
alone to upgrade. Clear it afterwards. Set `CONTENTION_WRECK_DOORS`
to the absolute Ash directory for the panel import and its later
verification. Use the legacy FBX importer for both mesh passes.

## Private UE checks · 18 December 2026

I reopened the upgraded set in UE 5.8 with all 48 main parts.
Across the eight assembled burnt vehicles at both heights (16 views,
29° seated bearing), mean base-colour luminance fell from .2153 with
the old material on Wreck13 to .0291 with the new material. The
older Vehicles kit averaged .0329. These linear measurements exclude
the sky and do not include lighting or the fire. The smallest loose
top occupied just 80 pixels at 150 m. Check it in shadow.

In a second UE 5.8 project I installed the 79 pinned packages,
upgraded the 48 main pieces and checked the new and old bounds
against the handoff. The optional kit contains six lower bodies
and 72 doors. It adds no intact vehicles. Each vehicle in the test
draws at most four door meshes, one body and one seated top.

Across the 24 panel comparisons (two factions, three fates, two
views and two heights) all three changes registered at both
heights. The lowest overlap of the complete split body with the
unsplit wreck was 96.58% at 40 m and 96.90% at 150 m in the second project. On
reopening the first, the minima were 96.31% and 96.72%. Camera
return and reset errors printed as zero to five decimals. The
test measures summed absolute differences in linear base colour
luminance. Some variation remains between the one-piece body and
the assembled panels. Use the same selected body on camera return.

A separate daylight and warm point-light check used four wreck
bodies with the light 95 cm above Fire. All four responded at
both heights. This checks the steel shader only. Check shadows,
fire and smoke placement, visible hits, part motion and five-wreck
cost under actual battle lights before acceptance.

### Five vehicles in a private stage

Five light vehicle wrecks with seated tops stood on the Vale ground
material, each with a warm point light. I rotated the order of three
captures across 48 repetitions after nine warm-ups. The alternatives
were complete bodies, split bodies with all 20 doors present and
the vehicles hidden. The test disabled shadows and omitted particles.

Median paired split minus complete elapsed time was .135 and .056 ms
at 40 m, .075 and .172 ms at 150 m. The largest difference at 150 m
was 23.235 ms. These are 1920 × 1080 scene captures with a blocking
pixel read. The timer excludes the actor visibility writes. Check
pooling, streaming and frame spikes in a live trace with fire, smoke,
moving turrets and falling pieces before setting a budget.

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
