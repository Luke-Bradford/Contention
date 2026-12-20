# Brodek Vale · paired side hit · #916 · 20 Dec 2026

On the art machine open `Saved/Art/index.html`, then **West lane → Watch side hit**.
At 40 m step through Hit, Panel, Landing and Rest. Look below the gun for the
gap in the skirt, then to the left of the muzzle for the sheet. At 150 m
use Approach and play through. Smoke is clearer than lost armour at that
height. The gun crosses part of the sheet's path. Grass still obscures some
metal and individual punctures are hard to see. The last frames are the
same scene after the plate has stopped. The audio is staged and starts muted.

## What is recorded

This is a private Unreal reconstruction of [the same west lane run](STRIKE.md).
The simulation supplies the pose, disarmed state, two launches on tick
1200 and knockout on 1216. The #1235 mode1_40 battle log supplies the
rounded launch XY and local contacts in `rivet_bake.OBSERVED`. The launch
height above grade is estimated at 1.18 m. Each straight guide runs from
the logged launch to the reconstructed first surface over 0.8 seconds. Those 16 simulation
ticks at 20 Hz span 96 plate solver steps at 120 Hz and 24 video frames.
The camera is held at 108 degrees, 50 degree field of view, with the sun
at 18 degrees and elevation 28 degrees. No UI.

The observer refits the hull to the pressed lane. It casts the two rays
against the actual ADC lower hull triangles and passes the ordered hits to
the panel and paint histories. The first penetration releases Lift at
station 3. The second reaches the bare hull. Both leave a mark on the hull
about 45 cm apart. The burst uses a clear path for each spark in this
isolated test. It cannot test cover or visibility. Previous developer
plate drops, other incoming rounds, firing units and crew are out of scope.

The private stage retains the original hull, turret pose and jammed barrel
for this unburned knockout. Old uses the whole Wreck13 swap for comparison.
New uses the Run 13 hull with Patina and local staining. Both use smoke
from the same outlet with heat off. The short reflected light, smoke rate,
wind and sound mix are study choices. No gameplay fire is inferred.

## Landing

The plate uses the stationary kick and the actual grade at 12.5 cm spacing
over a 22 m square. The observer advances the plate and adjacent supports
at 120 Hz until rest at step 258, 2.15 s after impact. The 30 fps picture
samples every fourth step. Three soil scuffs use the underlying triangles
at steps 70, 120 and 211. The two closely spaced impulses at 70 and 71
share a sound. The terrain here is assumed to be soil. The landing place
and time come from this solve and can differ from the live battle.

The low plants near the landing are checked against samples across the
plate at every physics step. Touched clumps retain their peak compression
through the bounce. This scales individual clumps vertically. It does
not bend individual blades or change cover. The pivot loop, regular
field boundary and isolated trees remain visible in the wider shot.

## Reproduce privately

Start with a fresh copy of the [Strike stage](STRIKE.md), with its
verified Passage files, lane.bin and already imported ground layers.
Include the Vale traffic default, the six source assets pinned in
[rivet_release.json](rivet_release.json) with dependencies, and the
Steel strike, Skid soil and Coal smoke materials. Keep study inputs
as siblings below Saved/Court. From the repo root in an MSVC shell use

```powershell
cl.exe /nologo /O2 /EHsc /std:c++20 /fp:precise /Itools/art/court /I"$Court/ArdentDamage916" /I"$Court/Spur916Kit" /I"$Court/Patina907" tools/art/court/rivet_take.cpp /Fo:"$Study/rivet.obj" /Fe:"$Study/rivet.exe"
python -B tools/art/court/rivet_bake.py $Study "$Study/rivet.exe"
python -B -m unittest discover -s tools/art/court -p test_rivet.py
python -B -m unittest discover -s tools/art -p test_ardent_contact.py
```

Use absolute paths for Court and Study. Steel907, Spur916Kit, ArdentDamage916
and Patina907 are required. The checked copy of the solve and optional
material live in `Saved/Court/Rivet916Kit`. The byte pins identify this
delivery. A fresh Unreal save can produce a different package hash.

In the disposable Reload project use `rivet_import.build(root)` once,
or use the delivered material copy. Leave a 60 second editor gap.
Call `rivet_study.record(root, dest)` with absolute Path arguments.
Look for the same impact and landing on reopen. With a new destination
and `film=True`, feed the resulting PNG sequence to

```powershell
python -B tools/art/court/rivet_encode.py $Study $Frames $NewFolder $AudioWork $Ffmpeg
```

The two local films are optional. The viewer hides the link if either
is missing. Never commit the films, recordings, solve or Unreal packages.

## Battle check still needed

Use actual ordered hits, grade, visibility and receiver in the engine.
Bind only to the compatible unburned ADC hull, keep the turret motion
and pass the lower-piece scar pack to custom primitive floats 0 through
31 on the individual hull. Reset on reuse. Preserve existing burning
and turret-loss paths. A single staged tank and draw plus readback
cannot establish cost at battle scale. Compare frame time, draw calls,
memory, pooled smoke and lights and hidden-unit behaviour before adoption.
