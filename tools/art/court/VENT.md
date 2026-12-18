# Penetration smoke on a moving LTV

18 December 2026, #907 and #916. On main 3b69939,
[Penetration](../../../Source/Contention/Private/ContentionVfxComponent.cpp)
schedules six dark puffs at the original hit plus 60 cm in Z. The last
starts 1.875 s after a 3 s event starts. At 6 m/s the vehicle has already
travelled 11.25 m. Use this optional volume to keep fresh smoke at the
puncture and previously released smoke in the air.

## Battle binding requested

1. Follow [HIT_CONTINUITY.md](HIT_CONTINUITY.md). On one visible
   confirmed penetration use the returned `Impact` immediately. Keep the
   impact flash, sparks, light and sound on the same contact and clock.
   Try one free `CourtDoor::Vent::Trail` slot *before* switching to a
   wreck. Only replace the six smoke puffs if `start` succeeds and the
   material is available. Keep the existing effect for uncertain
   contacts, trim, absent parts and unsupported vehicles. Never stack
   two wisps on the same event.
2. Supply the same state, lifetime and motion as for the mark, wind
   along UE world axes in cm/s with zero Z, `Config.Penetration.SmokeS`
   in seconds (0 exclusive to 60 inclusive) and the event seed. The
   source is the puncture's U,V on the current plate. The outward
   direction follows the face on that half of the fold. Speed includes
   hull rotation. A scraped or duplicate mark cannot start a trail.
3. Call `update` with age since `Impact.seconds` every presentation
   update, including while out of camera. Use the current motion,
   state and wind. Apply visibility rules before submitting instances.
   Stop on loss of visibility under fog. Never sample an unseen
   target. Drop expired or hidden effects without revealing a route.
   Only a valid observed history can reconstruct a trail on replay.
4. Draw using a shared movable ISM of unit cubes from
   `/Engine/BasicShapes/Cube`, no collision or shadows. Use
   `/Game/Bench/Court/Vent/M_Vent`. Use existing translucent sorting.
   Give each successful read one instance at `centre` (UE world cm)
   with `scale` as returned and `yaw` about Z in **radians**. Upload all
   17 custom floats each time. Sky is local daylight in 0–1. The
   material integrates a noisy density field through the bent path,
   with opaque depth clipping. It has no gameplay effect.

```cpp
// One free slot per selected effect. Events are paired by the presenter.
const bool useVent = trail.start(impact, state, motion, windCmps, smokeSeconds, eventSeed);
// On each presentation update, while the effect is admitted and visible
trail.update(ageSeconds, state, motion, windCmps);
CourtDoor::Vent::Draw draw;
if (trail.read(ageSeconds, sky, draw)) SubmitVent(draw);
if (trail.done(ageSeconds)) RetireVent();
```

`SubmitVent` and `RetireVent` stand for the presenter's batch and pool
operations. Remove stale instances on an empty read. Use `stop()` to
end emission without removing the last 1.5 s of airborne smoke. A
vehicle change, missing door, wreck swap, implausible jump or gap over
250 ms also stops the source. A stopped trail can still draw. Reset
with a new `start` on pool reuse. Never use this smoke for visibility,
ignition or damage. Wind and velocity belong to each parcel at emission.
Air can pass through solids and other translucent effects need sorting.

## Rebuild

Verify all four [release hashes](vent_release.json) in
`Saved/Court/Vent907`. Copy the private Install subtree with paths
intact. The field occupies 262,144 bytes in UE 5.8 staging. No new
third-party content. The hashes describe this delivery only.

* Bake the linear 64 cubed field in a new empty directory with
  `python -B tools/art/court/vent_bake.py <folder>` using NumPy and
  Pillow. RGB carries curl and alpha carries the soot variation.
* Add `tools/art/court` to the private editor Python path and call
  `vent_import.run(Path(folder), source_only=True)` on a fresh bake.
  Restart and repeat with `verify=True` as well. When reopening the
  supplied delivery use `vent_import.run(Path(release), verify=True)`.
  By default the importer verifies all four files under the supplied
  folder before loading the assets. The source-only option checks the
  PNG alone because new UE packages have fresh identifiers. Use the
  shared editor lock and 60 second gap.
* Run `python -B -m unittest discover -s tools/art/court -p test_vent.py`
  for the field. On Linux or macOS run
  `python -B -m unittest discover -s tools/art -p test_hit_continuity.py`
  for the sanitizer build and comparison with [the analytic straight
  path](vent_profile.py). The public C++ fixture uses a synthetic plate.

## Staging measurements · 18 December 2026

Base 3b69939, UE 5.8 D3D12. The private stage used the eight real ADC
and EDP doors, each whole on an intact vehicle and bent on a lowered
vehicle. The Python fixture evaluated a straight path at rest and at
6 m/s with wind (0.6, -0.4) m/s, seed 7. The hole was at (0.45, 0.55)
on each panel. The camera tracked the impact at screen centre.
A 284 by 196 crop kept the pixel scale of a 1920-wide 50 degree view.
A pixel counts if any linear RGB channel changed by more than .004
with smoke enabled. Each cell covers 16 placements.

| Smoke age | 40 m stationary | 40 m moving | 150 m stationary | 150 m moving |
| --- | ---: | ---: | ---: | ---: |
| 0.15 s | 64–150 | 79–190 | 7–16 | 8–22 |
| 0.60 s | 537–664 | 1187–1577 | 45–58 | 121–154 |
| 1.50 s | 1059–1542 | 3262–3772 | 65–127 | 437–475 |
| 2.50 s | 1089–1675 | 2900–3508 | 79–144 | 379–416 |

A changed pixel was within 1.6 pixels of the puncture in all 256
checks. In a separate bent ADC front door test at both heights, an
opaque screen blocked the effect completely. Switching seeds changed
498 and 43 pixels respectively. Restoring the seed reproduced the
original pixels. With emission ending at 0.6 s, the detached smoke
was below the threshold at 2.0 s, 1.4 s after release.

Five trails shared a 424 by 302 crop around one bent ADC vehicle.
Each entry below gives the median of 48 paired elapsed differences
in ms after eight warmups, alternating the order within each pair.

| Cost above empty or hidden batch | 40 m | 150 m |
| --- | ---: | ---: |
| Clear and rebuild moving instances from Python | 1.30 | 1.38 |
| Hold five stationary trails at 1.7 s | 0.30 | 0.41 |
| Hold five moving trails at 1.7 s | 0.55 | 0.49 |

The held passes compare visibility on and off with a populated batch.
All include scene capture and synchronous readback. Timing was noisy.
For example the middle half of the 40 m moving held differences ran
from 0.23 to 0.94 ms. These are staging comparisons only. Measure
native update cost, GPU time, ordering with hull fire, motion quality
and battle frame time in Vale before accepting the effect.
