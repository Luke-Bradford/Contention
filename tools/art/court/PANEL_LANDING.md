# Torn doors hitting the ground

18 December 2026 · #907 and #916 · private art delivery for the two Run 13 LTVs

[Clatter907](clatter_release.json) pins 16 local files under
`Saved/Court/Clatter907`. Keep the three Unreal packages together at
`/Game/Bench/Court/Clatter`. The other files are a source sheet and twelve
mono edits for audio review. No map, simulation, runtime or audio import changes.

## Binding for the Unreal lane

Use [hit continuity](HIT_CONTINUITY.md) to release a panel. Keep one
[sequence](panel_landing.h) with each independent [flight](DOOR_FLIGHT.md).
Reset both the sequence and completed step count at release, even on pool
reuse. Keep the seed fixed for this release. After the hit, the moving edge
can touch down well away from the vehicle, on a different surface.

```cpp
// One iteration per elapsed 1/120 s. Use the visible ground under this piece.
CourtDoor::RoadHit hit;
flight.tick(sample, &hit);
const auto bed = hit.impulse > 0. ? classify(hit.point) : CourtDoor::Landing::Bed::none;
const auto cue = sequence.contact(++completed, hit, bed, damp, releaseSeed);
```

* Classify dry earth and pavement at the reported world point in cm. Use
  `none` for unsupported surfaces. Pass dampness in [0,1]. Full wetness
  suppresses dust. The contact sound can still play.
* For a nonempty cue, use release time plus `cue.seconds` on the presentation
  clock. Apply listener delay once for sound only. Keep the response at
  `cue.point` as the door skips away. Discard suppressed events on a camera
  return. No extra shot, damage, collision, alert or information about an
  unseen vehicle. Leave a missing panel missing even if this entire effect
  is culled.
* The solver reports the support with the largest positive product of
  approach speed and resolved normal impulse per unit mass, including spin
  in the speed. It reuses the wheel surface samples supplied to the flight.
  Gentle sliding is silent. One softer rebound can play after at least 19
  steps from the first cue and five from the last positive contact, subject
  to its higher impulse and speed product threshold.
* Use `Landing::pose(draw, cue, secondsSinceCue, windCmPerSec, unitToSun, light)`
  while active. Draw one 100 cm engine cube with `M_Clatter`, no shadow.
  Apply `draw.centre` in world cm, `draw.axes` as world basis columns,
  `draw.scale` as instance scale and all 14 floats in order. Local +X is
  the incoming slide and +Z the surface normal. Remove a false result.
  Skip this transient before sacrificing the persistent door state.

## Sound for design review

Use `Audio/panel_{earth|pavement}_{strike|rebound}_{0|1|2}.wav` with
`cue.bed`, `cue.rebound` and `cue.take`. Apply gain and pitch as multipliers.
Reserve lower priority than the original impact. Please check audibility,
voice limits and fog of war with the [combat mix](../../../docs/design/combat-audio.md).

These are foley stand-ins. The [five existing CC0 sources](clatter_sources.json)
supply metal drops, asphalt strikes, dirt hits and gravel. The [edit](clatter_audio.py)
uses distinct metal takes, a short underlying thud and delayed grit. Each WAV
is 48 kHz mono PCM16. Before production import, design needs to check the
source pages and record the derived uses in `data/audio_sources.json`.
No new sound was downloaded. Waveform checks cannot establish whether these
cuts sound right in a firefight.

## Reproduction and checks

Use separate new folders for `clatter_bake.bake(out)` and
`clatter_audio.bake(cache, out)`. The second takes the existing numbered
MP3s from the local #802 cache. Tested with NumPy 2.5.5, Pillow 13.0.0,
SoundFile 0.14.0 and libsndfile 1.2.2. Check the release hashes before use.

* Build [test_door_flight.cpp](test_door_flight.cpp) as C++20 with
  `COURT_PANELS` and the Tumble907 include. Pass the Vale grade with SHA-256
  `28769d3b2b67d145ff18fae528a91bec6b13dd5063d13873fe12dc6d27e06caa`.
  On base 350c24d plus this change, MSVC tested 72 plate drops and 1,152
  real shape drops over flat ground, two slopes and three Vale patches
  (plate on flat and slopes only). Seeds 0 through 23 per set.
  All settled with identical sampled poses with and without contact output.
  390 had one cue and 834 had two. First cue times were 0.333–1.017 s.
* The separate [hit sequence](test_hit_continuity.cpp) with `COURT_CONTACTS`
  reached a strike and rest on a flat road for all 16 combinations of
  faction, door and intact or damaged driving pose.
* In a blank private UE 5.8 project use `clatter_import.run(bakeFolder)`,
  then `verify=True` in a fresh process. Copy the driving bent doors, their
  materials and the Vale ground and metalling materials with dependencies.
  Compile [clatter_trace.cpp](clatter_trace.cpp) against Tumble907 and save
  stdout as ASCII. Pass that path as a Path to [clatter_gpu.run](clatter_gpu.py).
  The trace uses first contacts only with seed 1271 times panel index 0–7.

### Private D3D12 SM6 results

At 0.15 s after contact, pixels changing by over .001 in any scene-linear RGB
channel between identical poses with dust off and on. Each range spans eight
doors over flat or ±12% slopes. The crop was 208 by 160 at 1920-wide scale,
50° horizontal field of view, pitches −42.17779° and −52.78174°.

| Bed | 40 m | 150 m |
| --- | ---: | ---: |
| Pavement | 242–595 | 17–60 |
| Earth | 633–994 | 59–113 |

All 32 start comparisons were clear. On the first ADC front door at both
heights and on both surfaces, zero amount, expiry and opaque cover each
gave zero changed pixels. Removing the door exposed 112 and 170 more
changed pixels at 40 m and 12 and 15 at 150 m respectively.

With `timing=True`, 20 flat-ground earth bursts shared one instanced batch.
Three runs per height, 34 alternating pairs per run after six warmups.
Median extra scene capture plus synchronous pixel readback at 1920 by 1080
ranged from 0.214 to 0.298 ms at 40 m and 0.100 to 0.215 ms at 150 m.
The volume reported 1,572,864 bytes after drawing. These isolated measurements
exclude gameplay, contact updates and audio. Live cost, motion, sound and
visual acceptance remain open.
