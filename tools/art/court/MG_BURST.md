# MG burst for #904

Staging handoff for the `mg` class on main at f8dd373. The private release lives in
`Saved/Court/Burst904`. Keep the existing combat packs in place for fallback.
The gunner and vehicle renderers, sound routing and simulation are unchanged.

## Bind one Shot

* When the firing crew is visible and its deployed prop is present, use the transformed
  `attach_m.muzzle` from the #1031 prop record. The local coordinates in metres are
  (0.71, 0, 0.333) for ADC and (0.75, 0, 0.333) for EDP. The record uses +X forward,
  +Y left and +Z up. Apply the same conversion used to import the prop.
  The current soldier position and pose height are a fallback. Keep the flash anchored
  to the tip through recoil. Let the tracer leave the launch point.
* Keep the three visual rounds at 0, 70 and 140 ms. Choose a take 0–4 from the cosmetic
  muzzle seed and round number. Use the front view near end-on, for example when the
  length of the projected unit firing direction in the camera plane is below 0.45.
  Hold both choices for that pulse. Draw for 60 ms with no extra fade or slow motion.
  Exposures 0–5 start at 0, 10, 20, 30, 40 and 50 ms. Use `floor(elapsed_ms / 10)`
  for `0 <= elapsed_ms < 60`.
  The cell is `12 * take + (front ? 6 : 0) + exposure`. A whole-sheet age sweep
  would play unrelated takes and tracer masks.
* Use `/Game/Bench/Court/Combat/M_MG_Burst` with its sibling
  `Textures/T_mg_burst`. Five ISM floats carry RGB gain, strength and
  `(cell + 0.5) / 64`. The unlit material adds straight linear RGB weighted by
  alpha. Keep the current flash size scaling. Check gain against exposure in battle.
  The side view points downrange along −V from UV (0.5, 0.9609375). The front
  view centres on the muzzle at (0.5, 0.5), without the side view's foot offset.
* Keep `DrawsTracer`, visibility clipping, speed, team colour and arrival time.
  Use **one** mask per admitted streak. Cells 60, 61 and 62 offer a tight core,
  halo and afterglow respectively. Stretch along +V toward the moving head at
  (0.5, 0.9609375). Cell 63 is a centred end-on dot. Retain the #1046 miss
  endpoint shared by sound and effects. No extra impacts or damage rolls.
  The current streak ISM only supplies RGB and points +U downrange. For this
  atlas route the MG streak through the five-float batch above, rotating the
  quad so +V follows the segment and swapping length and width. Preserve face
  winding and the current colour fade. Use a unit strength if RGB already fades.
* Play one matching `shot_mg` edit per admitted MG voice through the normal
  distance layer, volley grouping and travel delay. The three attacks are already
  in the file. Keep HMG separate. Test the fallback if the pack is absent.

## Reproduce offline

Use a new output directory. The sound inputs are the private #353 WAVs from
Cymeon 205901 (CC0-1.0, registered in `data/audio_sources.json`). This is the existing
lossy preview of a studio recording of blanks. The edits retain the source's
room tone. Revisit the source when judging the mix.
The recording digest guards the sample offsets. The last argument to the check
is an optional prior atlas for comparison.

```powershell
python -B tools/art/court/mg_burst.py Saved/Court/Burst904
python -B tools/art/court/mg_cuts.py D:/Contention/work/353/wav/shot_mg Saved/Court/Burst904/shot_mg
python -B tools/art/court/mg_check.py Saved/Court/Burst904 Saved/Court/Combat/Followup/Textures/flash_mg.png
python -B -m unittest discover -s tools/art/court -p test_mg_burst.py
```

Set `CONTENTION_BURST` to the absolute package directory. Run [mg_import.py](mg_import.py)
in a fresh UE 5.8 Python commandlet project with the shared importer available.
Reopen in a second commandlet with `CONTENTION_BURST_VERIFY=1` to check the saved
material dependency. Observe the shared editor lock and 60-second gap. Install
only the two checked packages from `Install/Content` with their paths intact.

## What was checked on 17 December

The CPU check samples straight RGBA using box mips and the same trilinear
clamp as the material. It tests four rotations and sixteen translations on
a quarter-pixel grid. Values are linear luminance times alpha at unit gain.
Each number is the lowest peak pixel across the tested placements and
applicable takes and views. The baseline uses the same sampler on the prior
`flash_mg.png`. These estimates exclude texture compression, occlusion, temporal
filtering, motion, overdraw and exposure.

| Screen width | Minimum MG quad | Prior first cell | New first cell | Lowest new value in first 34 ms |
| --- | --- | --- | --- | --- |
| 1280 | 7.04 px | 0.1427 | 0.3691 | 0.2322 |
| 1920 | 10.56 px | 0.3832 | 0.6091 | 0.2752 |

The 40 m and 150 m estimates assume slant distances of 60 m and 190 m, a
centred target and 90° horizontal field of view. The game's distance scaling
cancels the difference at both distances. The prior flash peaked later and
higher. The new one starts stronger and leaves a 10 ms dark gap between pulses.
The three 3 × 8 px profiles measured 0.4166, 0.4813 and 0.4839. The 3 × 3 px
end-on dot measured 0.1902.

Across twelve 820 ms mono WAVs, the strongest 4 ms RMS windows near the
three scheduled attacks centred 5.19–6.67 ms after their marks, before travel.
Check the live event, admitted voices, impact surface and final sound in a
busy Vale fight at both camera heights. Measure frame cost, overdraw and
dropped effects and voices with and without the pack. Battle readability,
mix and performance remain open.
