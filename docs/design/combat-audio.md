# Combat audio: gunfire, cracks, impacts, blasts, engines, ambience (v1: #321 designed)

What the player hears when men and vehicles fight. Built by the Unreal lane with UE's own audio
(MetaSounds, Sound Concurrency, submixes; no middleware, research spike 04 §7.1). Numbers live in
`data/audio.json` (schema `data/schema/audio.schema.json`); every source file and its licence is listed in
`data/audio_sources.json` (schema `data/schema/audio_sources.schema.json`). Research:
`docs/research/30-combat-audio.md`. The look of the same events is `combat-vfx.md`; this page reuses its
event pairing, its outcomes and its arrival times, and adds nothing to the sim.

**Golden rule 3 holds everywhere on this page:** every sound is started from a sim event
(`World::events()`) or a sim read (`smokeClouds()`, `roundsInFlight()`, positions and speeds), never the
reverse. Sound changes no result, hash or RNG draw. The sim never reads `audio.json` or
`audio_sources.json`, so neither is in `DataTables::contentHash()` and **no reference hash changes**.

## 1. Terms
Everything in `combat-vfx.md` §1 (step, shooter S, target T, class, d, camera height h, focus, shown,
cosmetic RNG) means the same here. Added:

| Term | Meaning |
| --- | --- |
| class | a weapon's class: `vfx.json` → `weapons[weapon id]`. **One map for looks and sound**; `audio.json` → `weapon_classes` has the same keys as `vfx.json` → `weapon_classes` |
| listener | the **focus** (ground point under the screen centre), not the camera. Research spike 04 §7.2: a listener at the camera makes everything sound far when zoomed out |
| source point | where a sound comes from: the shooter's position for a shown shooter's report, the round's end point for impacts, I for blasts (§2) |
| d₂ | 2D distance, source point to focus, metres |
| heard distance d_h | §3.1: d₂ plus a share of the camera height |
| set | a named group of sound files (`audio.json` → `sets`), e.g. `shot_rifle`. Files: `/Game/Audio/<set>/…` in Perforce |
| layered set | a set with four sub-folders `close`, `mid`, `far`, `distant` (§3.3), played as **one voice** (one MetaSound with four layer gains) |
| level_db | a mix level in dB relative to a rifle shot heard at `ref_m`. **Not a real sound pressure level** (§13) |
| category | the mix bus of a set: `shots`, `cracks`, `impacts`, `blasts`, `launches`, `incoming`, `vehicles`, `ambience`, `wind`, `battle_bed` (one submix each) |
| t₀ | the presentation time of a step: when its events are handed to the view (the same clock `combat-vfx.md` §2.1 delays effects from) |

## 2. Events to sounds
| Sim event or read | Sound | Source point | Starts at t₀ + | Section |
| --- | --- | --- | --- | --- |
| `Shot` (class with a sound) | the class's report (or launch for rocket and missile) | shooter, or the unseen point (§4.2) | delay(source) | §4.1, §5 |
| `Shot`, supersonic, path near the focus | crack | on the path (§4.4) | t_crack | §4.4 |
| `Shot` outcome **miss** or **cover** | surface impact | M, or the cover face | t_f + delay(end) | §6 |
| `Shot` outcome **hit** | soft hit, or armour bounce or penetration | aim point | t_f + delay(end) | §6 |
| `Impact`, shell HE | blast (+ debris when near) | I | direct: t_f + delay(I); indirect: delay(I) | §7.1 |
| `Impact`, shell Smoke | smoke shell burst | I | delay(I) | §7.2 |
| `RoundLaunched` from an own or spotted tube | launch (mortar, howitzer, mlrs class) | the tube | delay(tube) | §4.3 |
| `roundsInFlight()`: enemy round near own men, last 40 steps | incoming whistle | I | the 40th step before landing, no delay | §7.3 |
| `SmokeLaunched`, source discharger | discharger ripple | the vehicle | delay(vehicle) | §7.2 |
| a new grenade cloud in `smokeClouds()` | pop and hiss | the cloud centre | delay(centre) | §7.2 |
| a shown, living vehicle | engine and tracks loops | the vehicle | continuous | §8 |
| always | wind, birds, terrain beds, battle bed | not positioned (2D) | continuous | §9 |

Pairing a `Shot` with its outcome, the end point, `t_f` and blast victims are exactly `combat-vfx.md` §2
(build the audio on the same `ContentionVfx` pairing function; do not write a second one). Class `none`
(`breach_charge`) has `weapon_classes.none = null`: no sound at all. `Kill` plays **no sound**: no cries,
no death sounds (taste, §16, matching "no gore" in `combat-vfx.md` §4.2). Blast victims get no extra sound
(the blast covers it).

## 3. How far, how loud, how late
### 3.1 Heard distance
```
d_h = sqrt(d₂² + (camera_height_frac × h)²)        # camera_height_frac = 0.1
```
The camera term makes the whole field a little more distant as the player zooms out (at the operational
height, 1,500 m, nothing is nearer than 150 m), so per-man detail fades without a special rule. Source
heights are ignored (a shot from an upper window sounds like one from the street).

### 3.2 Loudness
```
dist_db  = −20 × rolloff × log10(max(d_h, ref_m) / ref_m)          # rolloff 0.8, ref_m 10
total_db = level_db + dist_db + mix_db(category, h) + variation    # mix_db: §10, variation: §3.6
```
A sound is **started only when** `d_h ≤ max_m` of its entry **and** `total_db ≥ cutoff_db` (−40). A loop
(§8, §9) below the cutoff is virtual (silent, still tracked) and comes back when it rises above it.
`rolloff` 0.8 is softer than the physical inverse-distance law (1.0, 6 dB per doubling): 4.8 dB per
doubling keeps a firefight 800 m away audible (fun first, §13).

**Air absorption** as a low-pass filter on the voice:
```
cutoff_hz = clamp(max_hz × (full_m / max(d_h, full_m))^exponent, min_hz, max_hz)   # 20,000 Hz, 100 m, 0.7, 600 Hz
```

### 3.3 Distance layers (crack and thump by distance)
A layered set has four recordings of the same event: **close** (mechanism and full report), **mid**
(report with ground reflection), **far** (low-passed boom, the "thump"), **distant** (rumble). `layers_m =
[B₁, B₂, B₃]` are the crossovers close→mid, mid→far, far→distant. With `w = xfade_frac` (0.4), around each
Bᵢ the two neighbouring layers cross-fade with equal power over `[Bᵢ(1 − w/2), Bᵢ(1 + w/2)]`:
```
u = (d_h − Bᵢ(1 − w/2)) / (Bᵢ × w)
g_out = cos(π/2 × u),  g_in = sin(π/2 × u)          # g_out² + g_in² = 1
```
Outside every cross-fade exactly one layer has gain 1, the others 0. C++ computes the four gains (a pure
function) and passes `GainClose`, `GainMid`, `GainFar`, `GainDistant` and `LowpassHz` to the set's
MetaSound when it starts. The layers are fixed for the voice's life (a 2 s boom does not change as the
camera moves).

| Class | Set | level_db | B₁ / B₂ / B₃ m | max_m |
| --- | --- | --- | --- | --- |
| rifle | `shot_rifle` | 0 | 50 / 300 / 1,000 | 2,500 |
| mg | `shot_mg` (a 3-round burst: one Shot ≈ 3 rounds, `combat-vfx.md` §3.2) | +1 | 50 / 300 / 1,000 | 2,500 |
| hmg | `shot_hmg` (3 rounds) | +4 | 80 / 500 / 1,500 | 4,000 |
| autocannon | `shot_autocannon` (2 rounds) | +6 | 80 / 500 / 1,500 | 4,000 |
| tank_gun | `shot_tank_gun` | +12 | 150 / 800 / 3,000 | 8,000 |
| agl | `shot_agl` | −2 | 40 / 200 / 600 | 1,500 |
| rocket | `launch_rocket` | +6 | 60 / 300 / 1,000 | 2,000 |
| missile | `launch_missile` (ATGMs, loitering munition, SAMs) | +4 | 60 / 300 / 1,000 | 2,000 |
| mortar | `launch_mortar` | +4 | 60 / 400 / 1,500 | 4,000 |
| howitzer | `launch_howitzer` | +14 | 200 / 1,500 / 6,000 | 20,000 |
| mlrs | `launch_mlrs` | +12 | 200 / 1,500 / 6,000 | 20,000 |

### 3.4 Speed of sound and scheduling
```
delay = min(d_h / speed_of_sound_mps, max_delay_s)        # 343 m/s (20 °C), cap 4 s
```
A shot is seen at once (muzzle flash) and heard `delay` later; an impact is seen at `t_f` and heard at
`t_f + delay` (§2). **The scheduler**: a list of pending sounds, each with a start time on the presentation
clock, a source point, a set and its gains. Distance, delay, layers and gain are fixed **when the sound is
scheduled** (the listener at t₀); the spatial pan follows the live listener at play time (UE spatialisation,
binaural off, stereo pan only). The clock is game time: a paused game pauses pending sounds.

The cap (4 s ≈ 1,372 m) keeps a far event tied to what the player saw; on today's 1 km maps it bites only
for corner-to-corner sounds.

### 3.5 Worked example
An ADC rifleman fires 300 m from the focus; camera at the tactical start height (90 m):
- `d_h = sqrt(300² + 9²) = 300.13 m`; delay `0.875 s`.
- `dist_db = −16 × log10(30.013) = −23.64 dB`; `mix_db(shots, 90) = 0` → `total_db = −23.64` (above −40: played).
- Layers: 300.13 lies in the mid→far cross-fade [240, 360]: `u = 0.5011`, mid 0.7059, far 0.7084 (half
  report, half thump). Low-pass 9,266 Hz.

The same rifle seen from the operational height (1,500 m) at 600 m from the focus: `d_h = 618.47`, delay
1.803 s, `dist_db = −28.66`, `mix_db(shots, 1500) = −6` → −34.66, still heard, as a pure far-layer thump
low-passed to 5,586 Hz.

A tank gun 1,200 m from the focus (h 90): `d_h = 1,200.03`, delay 3.499 s, `12 − 33.27 = −21.27 dB`, far
layer only, low-pass 3,512 Hz.

### 3.6 Variation
Each start picks a file of the set (or of the layer folder) with the cosmetic RNG (`combat-vfx.md` §1:
`FRandomStream` seeded with `HashCombine(step, event index)`, never `simcore::Rng`), never one of the last
`no_repeat` (2) files that set played; and draws `pitch × (1 ± pitch_pct %)` (4 %) and `± gain_db` (1.5 dB),
uniform. A set needs at least `no_repeat + 1` files per folder to avoid repeats; with fewer it plays what it
has.

## 4. Weapons
### 4.1 The report
On each `Shot` of a class with a sound (all but `none`): the class set at the source point at
`t₀ + delay` (§3), unless it joins a volley (§5). Rockets and missiles play their launch set as their
report. The report is played **whatever the fog**, at the source point of §4.2 when the shooter is not
shown.

### 4.2 Unseen shooters (fog, `hud.md` §8)
The sound must not tell the player more than the HUD does (the bearing, not the place, `hud.md` §8.3). For
a Shot whose shooter is **not shown**:
- the **source point** is the start of the unseen streak: 40 m back from the round's end point along the
  shot line (`ContentionFog::TracerStart`, as `combat-vfx.md` §3.4);
- the distance used for layers, loudness, low-pass and delay is `max(d_h, unseen_min_m)` (300 m): the
  player hears "firing over there", muffled, never "a man 20 m from my squad";
- cracks use the same 40 m stretch as the path (§4.4).

A vehicle that is not shown is silent (§8). Explosions ignore fog, as their look does (`combat-vfx.md` §5).

### 4.3 Indirect fire launches
On `RoundLaunched` from a tube that is own or spotted (`indirect-fire.md` §9: unspotted enemy tubes show
and sound nothing): the class set (`launch_mortar`, `launch_howitzer`, `launch_mlrs`) at the tube, at
`t₀ + delay`. Not grouped into volleys (§5); a battery's rounds come several seconds apart anyway.

### 4.4 The supersonic crack
A supersonic round drags a shock cone (Mach angle θ, sin θ = 1/M). A listener near its path hears the
**crack** from where the cone crossed him, **before** the muzzle report arrives if he is downrange: this
"crack-thump" is how soldiers judge range (research note §3). Rule, for a Shot of a class with a `crack`
entry, with A = source point (shooter, or the unseen point of §4.2), E = the round's end point, F = focus,
all 2D:
```
dist = |E − A|;   u = (E − A) / dist
s_c  = (F − A) · u                  # how far along the path the focus lies
r_c  = |(F − A) − s_c u|            # how far off the path
v    = dist / t_f                   # the drawn speed (combat-vfx.md §2.1), so the crack matches the tracer
M    = v / speed_of_sound_mps
s_e  = s_c − r_c × sqrt(M² − 1)     # the point on the path whose shock reaches F
heard  iff  M > 1  and  r_c ≤ crack.radius_m  and  0 ≤ s_e ≤ dist
t_crack = s_e / v + r_c × M / speed_of_sound_mps            # after t₀
```
- **Inside the cone only:** `s_e < 0` means the focus is beside or behind the shooter (the shock has not
  formed there); `s_e > dist` means the round stopped first. Neither hears a crack.
- `radius_m` is 20 m (rifle, mg), 30 m (hmg), 35 m (autocannon), 40 m (tank gun). Real cracks carry
  hundreds of metres; ours mark "rounds snapping past where I am looking" (fun first, §13).
- One crack per Shot (an `mg` Shot's three rounds make one crack). Category `cracks`: at the operational
  height `mix_db` is −60, so cracks are a close and tactical sound.
- No distance layers, no delay cap: `crack_small` or `crack_large`, gain `level_db` of the class at
  `d_h = r_c` (so: at most `dist_db` of 20–40 m).

**Worked example:** a rifle (900 m/s) fires at a target 300 m away; the focus lies 250 m along the line and
10 m to its side; camera 90 m. `t_f = 300 / 900 = 0.333 s`, `v = 900`, `M = 2.6239`,
`sqrt(M² − 1) = 2.4259`, `s_e = 250 − 24.26 = 225.74`, `t_crack = 0.2508 + 0.0765 = 0.327 s`. The thump:
`d_h = sqrt(250² + 10² + 9²) = 250.36`, delay 0.730 s. The player hears **crack … thump** 0.40 s apart.
With the focus 50 m behind the shooter (s_c = −50) `s_e < 0`: report only.

## 5. Volleys: 50 rifles are not 50 voices
A section firing makes one sound, not nine. For Shots of classes with `volley: true` (rifle, mg, hmg) whose
`d_h ≥ volley.min_distance_m` (60):
1. **Window:** steps are cut into windows of `window_steps` (3 steps, 0.15 s): window `k = floor(step / 3)`.
2. **Key:** (class, unseen yes/no, cell of the source point on a `cell_m` grid: `floor(x / 40)`,
   `floor(y / 40)`).
3. **One voice per key and window,** when the window's last step has been read: n = the Shots in it;
   source point = the mean of their source points; start time = the first Shot's step t₀ + delay(mean
   point); `boost_db = min(boost_max_db, boost_db_per_decade × log10 n)` (5 dB per decade, at most 6 dB,
   gentler than the +10·log10 n of n equal sources: a volley should read as more, not as louder); file
   variant `volley` when `n ≥ group_min` (3; files of several overlapping shots, sub-folder `volley/` in each
   layer), else `single`.
4. **No lag:** the window closes at most 2 steps (0.10 s) after its first Shot; every grouped Shot is at
   least 60 m away, so its delay is at least 0.175 s, and the voice still starts on time.

Shots nearer than 60 m play one voice each: near the focus there are few of them, and their timing against
the muzzle flash matters. Cracks (§4.4) and impacts (§6) are not grouped.

Example: an EDP rifle squad 400 m away fires 6 Shots in one window, 4 in cell (10, 22) and 2 in (11, 22): two
voices, a `volley` with +3.01 dB and a `single` with +1.51 dB, each about 1.17 s after the first Shot.

## 6. Impacts and hits
At the round's end point, `t_f + delay(end point)` after t₀, only when `d_h ≤ impacts.max_m` (150 m):
- **miss** (at M) or **cover** (on the face): the surface's set, `audio.json` → `surfaces` (same keys as
  `vfx.json` → `surfaces`, and the surface is found the same way, `combat-vfx.md` §4.1): soil (open, field,
  track), asphalt (road), foliage (forest, hedge), concrete (urban), mud (marsh), water, stone (wall), plaster
  (building), metal (hulk). `level_db` −6 for all.
- **hit on a soft target:** `hit_soft` (−10 dB, max 60 m): a muffled thud, no cries.
- **armoured target:** bounce or penetration by the rule of `combat-vfx.md` §4.2 (stop-gap until #149, then
  the `Bounce` / `Penetration` events): `hit_bounce` (clang and whine, 0 dB, 400 m) or `hit_pen` (heavy slam,
  +6 dB, 1,500 m, category `blasts` so a penetration is never lost in rifle noise).

At the operational height impacts are off (`mix_db` −60, §10).

## 7. Blasts, smoke, incoming
### 7.1 HE blasts
On an `Impact` with shell HE: `audio.json` → `blasts[weapon]` (keys = `vfx.json` → `blasts`), a layered
set at I. Direct HE at `t₀ + t_f + delay(I)`, indirect at `t₀ + delay(I)`. Heard whatever the fog.

| Weapons | Set | level_db | B₁ / B₂ / B₃ m | max_m |
| --- | --- | --- | --- | --- |
| `agl_40` | `blast_small` | +4 | 40 / 250 / 800 | 2,000 |
| `breach_charge` (`engineers.md` §2.3; its blast event comes with sim #448) | `blast_medium` | +8 | 80 / 500 / 2,000 | 6,000 |
| `cannon_105/120/125`, `mortar_81` | `blast_medium` | +10 | 80 / 500 / 2,000 | 6,000 |
| `mortar_120`, `mortar_120_guided` | `blast_large` | +13 | 100 / 700 / 2,500 | 8,000 |
| `rocket_122` | `blast_heavy` | +15 | 150 / 1,000 / 4,000 | 12,000 |
| `howitzer_152/155` | `blast_heavy` | +16 | 150 / 1,000 / 4,000 | 12,000 |

**Debris:** when `d_h ≤ debris.max_m` (200 m), `blast_debris` (earth and stones falling back, −4 dB) at I,
`debris.delay_s` (0.6 s) after the blast.

Example: a `mortar_120` lands 150 m from the focus, camera 90 m: `d_h = 150.27`, delay 0.438 s,
`13 − 18.83 = −5.83 dB` (mid layer only: 150.27 lies between the cross-fades [80, 120] and [560, 840]),
low-pass 15,039 Hz; debris at 1.038 s.

### 7.2 Smoke
- **Grenade:** when a new cloud from a grenade appears in `smokeClouds()` (presentation compares cloud ids
  between steps), `smoke_pop_hiss` (−6 dB, 200 m) at its centre: a pop, then the canister's hiss.
- **Discharger:** on `SmokeLaunched` with source `discharger`, `smoke_discharger` (+2 dB, 800 m) at the
  vehicle: a ripple of dull pops.
- **Mortar smoke shell:** on an `Impact` with shell Smoke, `smoke[weapon]` (`mortar_81`: 0 dB, 1,000 m;
  `mortar_120`: +2 dB, 1,200 m) at I: a muffled crack, no blast, no debris. A smoke Impact from a weapon
  with no `smoke` entry is silent.

### 7.3 Incoming
`indirect-fire.md` §9 already says when: an enemy round whose I is within its `supp_radius_m` of any own
soldier, for its last 40 steps (2 s). The sound: `incoming[class of the weapon]` (`incoming_mortar` for the
mortar class, `incoming_heavy` for howitzer and mlrs), a 2 s file that ends at impact, at I, started at
once (no distance delay: it is the warning, fun first). Ends with the round's step (the blast follows by §7.1).
**Never dropped** (§11).

## 8. Vehicles: engines and tracks
Each **shown**, living vehicle (a soldier whose unit drives, `simcore::vehicleMobility(class)`) plays two loops
at its position: engine, and tracks if its chassis has them. Unseen enemy vehicles are silent (fog wins over
"hear the tanks before you see them", §16). A vehicle's `Kill` fades its loops out over 0.5 s.

**Chassis** = `vehicles.by_class[unit class][mobility]`, mobility from the `units.csv` `mobility`
column (`vehicles.md` §2.2–§3; built in #97, which deleted `simcore::vehicleMobility(class)`):

| Chassis | Classes | Engine set | Tracks set | idle / full dB | load dB | pitch idle → full | tracks dB, full at | max_m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `tracked_heavy` | mbt (tracked) | `engine_tracked_heavy` | `tracks_heavy` | −6 / +4 | +3 | 0.85 → 1.35 | 0, 8 m/s | 600 |
| `tracked_medium` | ifv, apc, artillery, aa, truck (tracked) | `engine_tracked_medium` | `tracks_medium` | −8 / +2 | +3 | 0.9 → 1.4 | −2, 8 m/s | 500 |
| `wheeled_heavy` | mbt, ifv, apc, artillery, aa (wheeled) | `engine_wheeled_heavy` | – | −10 / 0 | +3 | 0.9 → 1.5 | – | 400 |
| `wheeled_light` | truck (wheeled) | `engine_wheeled_light` | – | −14 / −4 | +2 | 0.9 → 1.6 | – | 250 |

Each frame, with `v = |soldierSpeed(i)|` and `v_max = speed_road_kmh / 3.6` of the unit:
```
s          = clamp(v / v_max, 0, 1)
pitch      = idle_pitch + (full_pitch − idle_pitch) × s
engine_db  = idle_db + (full_db − idle_db) × s + (load_db if v − v(load_window_s ago) ≥ load_min_dv_mps)   # 0.5 s, 0.2 m/s
tracks_db  = tracks_db + 20 × log10(min(1, v / tracks_full_mps))      # silent at v = 0
```
plus `dist_db` and `mix_db(vehicles, h)` (§3.2, §10); low-pass by §3.2; no distance layers, no delay (a
continuous loop). Pitch, gains and filter are updated every frame (eased over 0.2 s).

Example: an `adc_mbt` (tracked, road 68 km/h = 18.9 m/s) at 30 km/h (8.33 m/s), steady: `s = 0.441`, pitch
1.071, engine −1.59 dB, tracks 0 dB (8.33 ≥ 8); accelerating, engine +1.41 dB.

## 9. Ambience
All 2D (not positioned), always running, each in its category.
- **Wind:** `amb_wind`, −6 dB. Louder the higher the camera (§10: the map-table hears wind over the field).
  Weather (#331) will drive it later.
- **Terrain beds:** every `update_s` (1 s), over the cells within `sample_radius_m` (100 m) of the focus,
  `f_b` = the share of cells whose surface (feature, else terrain class, as §6) is in bed b's `surfaces`.
  Bed amplitude = `f_b` (gain `level_db + 20 log10 f_b`, silent at 0), eased over `xfade_s` (2 s). Beds:
  `open` (open, field, track, road), `forest` (forest, hedge), `village` (urban, wall, building, hulk; an
  empty village: a loose shutter, a distant dog, never people), `water` (water, marsh). Each surface is in at
  most one bed.
- **Birds go quiet under fire:** `amb_birds` (−8 dB) × a multiplier m in [0, 1], m = 1 at the start. A
  **disturbance** is a Shot whose source point or end point lies within `shot_radius_m` (250 m) of the focus,
  or an `Impact` within `impact_radius_m` (400 m). Each frame: while less than `hold_s` (20 s) has passed since
  the last disturbance, m falls by `dt / fade_out_s` (1 s); after that it rises by `dt / recover_s` (30 s);
  clamped to [0, 1]. So birds stop within a second of a nearby burst and come back half a minute after the last
  one: the silence itself says "fighting here". Panning the camera to a quiet area brings them back only after
  the hold (they are tied to the area around the focus, which is good enough).
- **Battle bed:** `amb_battle_bed`, the far rumble of a battle beyond what is played voice by voice.
  `I = (Shots + impact_weight × Impacts) / window_s` over the last `window_s` (2 s), counting **every** Shot
  and Impact in the world (they are many, far, and give away nothing a player would not hear). Gain:
  `level_db + 10 log10(min(1, I / full_per_s))` (−4 dB; full at 40 per s); silent at I = 0. Example: 12 Shots/s
  → −9.23 dB before the mix.

## 10. The camera-height mix
Each category has a gain curve over the camera height: `mix.categories[cat] = [g_close, g_tactical,
g_operational]` at `mix.anchors_m = [12, 90, 1,500]` (the `hud.md` §3 bands), interpolated **linearly in
ln h** between anchors and held flat outside them:
```
for h between anchors a and b:  u = (ln h − ln a) / (ln b − ln a);  mix_db = g_a + u × (g_b − g_a)
```
| Category | close (12 m) | tactical (90 m) | operational (1,500 m) | At 400 m |
| --- | --- | --- | --- | --- |
| shots | 0 | 0 | −6 | −3.18 |
| cracks | 0 | −3 | −60 | −33.22 |
| impacts | 0 | −3 | −60 | −33.22 |
| blasts | 0 | 0 | −3 | −1.59 |
| launches | 0 | 0 | −4 | −2.12 |
| incoming | 0 | 0 | −3 | −1.59 |
| vehicles | 0 | −2 | −12 | −7.30 |
| ambience (birds, beds) | 0 | −3 | −20 | −12.01 |
| wind | −18 | −12 | −3 | −7.23 |
| battle_bed | −30 | −18 | −6 | −11.64 |

The idea: **close** is the soldier's ear (mechanisms, cracks, impacts, birds); **tactical** is the squad
leader's (reports, cracks, engines); **operational** is the map table (wind, the battle bed, blasts and
volleys carrying across the field, no per-man detail). Together with §3.1 this is the whole zoom rule.

## 11. Voice budget
UE plays at most `real_voices` (64) at once (spike 04 §9.1: 64–96). Per category concurrent voices
(`budget.voices`; one Sound Concurrency group each; `ambience` covers ambience, wind and battle_bed):
shots 20, cracks 6, impacts 8, blasts 8, launches 4, incoming 4, vehicles 8 (an engine and its tracks are
two), ambience 6. Sum 64.

Per frame, in this order:
1. Candidates are the scheduled sounds whose start time has come, with their `total_db` (§3.2).
2. At most `starts_per_frame` (16) start; if more are due, the loudest start and the rest are **dropped**
   (not delayed: late sound is worse than none).
3. A start into a full category **replaces** that category's quietest playing voice when it is at least
   `replace_margin_db` (3 dB) louder; otherwise it is dropped.
4. **Never dropped** and never replaced: incoming (§7.3), and blasts and penetrations with
   `total_db ≥ never_drop_db` (−20). They may exceed the per-frame start limit; if a category is full of
   never-drop voices, the oldest of them is replaced.
5. Loops (§8, §9) are virtualised, not dropped: UE keeps their time and they return when louder ones end.
   The ambience loops (wind, birds, battle bed, four terrain beds) are 7 for 6 `ambience` voices: when all
   are audible the quietest (usually a terrain bed at a low share) is virtual. Intended; beds are faint.

Every dropped Shot still counts for the battle bed (§9). Nothing dropped changes the sim. Ties (equal
`total_db`) break by step, then event index, so the same replay sounds the same.

## 12. Sources and licences
### 12.1 What we may use
**Free only, no attribution debts** (PO: free assets only):

| Licence (`audio_sources.json` key) | May use | Commit the raw file to git? |
| --- | --- | --- |
| `CC0-1.0` (Freesound and other CC0 sites) | yes, no credit needed | yes, but we don't (§12.2) |
| `sonniss-gdc` (#GameAudioGDC bundles, licence v2.0, 2026-08-27) | yes: commercial, royalty-free, no attribution | **never**: the licence forbids supplying the sounds as sound effects to anyone; the repo is public |
| `own` (synthesis by a repo script or a MetaSound, our recordings) | yes | yes |

Not allowed: CC-BY (needs a credits screen we do not have yet), CC-BY-NC and anything non-commercial, paid
packs (until the PO says otherwise), anything ripped from video (Freesound uploads cut from news or military
videos: the uploader may not hold the rights to waive), and AI-generated audio trained on others' sounds.
Sonniss forbids using its files for AI/ML training; we never do.

### 12.2 Where files live and the manifest
- Audio files go to **Perforce** under `Content/Audio/<set>/[<layer>/][single|volley/]` (git-ignored). The
  repo has only `data/audio_sources.json`.
- **One manifest entry per source file**: set, status (`candidate`, `imported`, `rejected`), licence,
  source (`freesound`, `sonniss`, `metasound`, `script` (made by a repo script, e.g.
  `tools/unreal/audio_prep_353.py`), `recording`), URL (the Freesound page; for Sonniss the bundle
  page, with the year and vendor folder in `title`/`notes`), author, title, `content_path` (`/Game/Audio/…`,
  required once imported; a list of folders when the file's cuts went to several layer folders, e.g. one MG
  recording cut into `shot_mg/{close,mid,far,distant}/single`), notes. The schema forces Freesound entries to
  be CC0 with a freesound.org URL, Sonniss entries to be `sonniss-gdc`, synthesis (`metasound`, `script`) and recordings `own`.
- **A file cut into several sets is still one entry** (the validator rejects a URL listed twice): `set` is the
  set it is the real sound for, `content_path` lists every folder its cuts went to, in any set. Example: the
  shoulder-launcher recording is `set: launch_rocket` with the `launch_rocket`, `launch_missile` and `launch_mlrs`
  layer folders in `content_path`.
- **`stand_in_for`** (optional, #806): the sets where the file plays only as a stand-in (a real file, not the
  real sound), so it is to be replaced there (§12.4). Absent means the file is the real sound everywhere it
  plays. When a real file replaces it, the new file gets its own entry and the old entry loses that set's
  folders from `content_path` and the set from `stand_in_for`.
- **Licence check per file:** before import, open the file's page and read the licence there (Freesound
  shows it on every sound page; a Sonniss vendor folder may carry its own licence text: read it). A file whose
  page says anything other than CC0 is not imported.
- Downloads go **through the throttle proxy** at `127.0.0.1:3128` (shared slow line). The 2026 Sonniss
  bundle is ~7.5 GB: fetch only the vendor folders the sets need, not the whole bundle.
- Rejected files stay listed with the reason, so nobody picks them again.

### 12.3 Starting candidates
`audio_sources.json` lists 18 CC0 or own candidates (licences read on their pages on 2026-12-08) and 3
rejected. Gaps no CC0 field recording fills: **the supersonic crack** (synthesise an N-wave in MetaSounds:
a 0.3–1 ms rise, a linear fall through zero over ~0.3 ms for 5.56 mm to ~0.6 ms for 12.7 mm, then a short
high-passed tail), **impacts by surface**, **smoke pops**, **modern MG and autocannon**: take them from the
Sonniss bundles (2015–2026 bundles are all free; weapons, impacts and explosions are well covered there).
The Sonniss site could not be reached by script in #802 (§12.4), so most of these gaps are now filled by
Freesound stand-ins; the Sonniss files are still the target for them.

### 12.4 Imported so far (#353, #797, #802)
On 2026-12-13 the 16 Freesound candidates and both crack sets went into Perforce (`status: imported`; licences
re-read on each page that day, all CC0). The Freesound files are the site's HQ **previews** (lossy MP3,
decoded to 16-bit WAV): the originals need a login. Replace each with its original when the PO downloads it;
`content_path` stays the same. The cracks are 3 N-wave variants per set made by
`tools/unreal/audio_prep_353.py` (`source: script`). No file was rejected on import.

On 2026-12-13 #802 (PR #805) filled 32 of the 33 sets that were still empty: 146 files from 28 new CC0
Freesound previews (same preview caveat as above), three files already listed (the 100 mm gun recording, and
two far rifle shots mixed into the battle bed) and 5 synthesised sets, all made by
`tools/unreal/audio_prep_802.py`. The Sonniss site answered the script with a browser challenge, so no Sonniss
file came in. For #806 every one of the 29 Freesound pages was read again on 2026-12-13: all CC0, the
author matches, and no description names a video, film or extraction (§12.1). `audio_sources.json` has one entry
per source file (§12.2): 33 new entries, and the 100 mm gun and the two rifle shots have their extra folders
added to their #353 entries.

**The only empty set is `shot_autocannon`** (it logs once and plays nothing, T-AUD-12; the slice battle never
schedules it). It needs a Sonniss file or a recording. **Source rule for an empty set or a stand-in, in
order:** (1) a Sonniss #GameAudioGDC bundle vendor folder (free, `sonniss-gdc`, Perforce only; §12.3: weapons,
impacts and explosions are well covered there); (2) a CC0 Freesound field recording that passes §12.1;
(3) synthesis by script, only for sounds that are mostly shaped noise: the smoke grenade's pop and hiss, the
discharger's ripple of pops, the smoke shell's muffled crack, and the incoming whistle and rush. Never a paid
pack or a licence outside §12.1. Realism and fun agree here: a real recording reads as real at every distance
layer, a synthesised gunshot or blast does not.

**Synthesised smoke (decided in #806): allowed.** #802 synthesised `smoke_discharger` and `smoke_shell` as well
as the two sounds rule 3 first named. Both stay, and rule 3 above now names them. They are short band-noise
pops with no mechanism a listener knows (no bolt, no motor, no blast body): `audio.json` asks for "a ripple of
dull pops" and "muffled crack, no blast". The test is the rule's own (mostly shaped noise), not the list of
examples. They are not on the stand-in list; a real recording that sounds better may still replace them.

**Stand-ins (to replace).** A stand-in is a real file that is not the real sound; it plays so the set is not
silent. `stand_in_for` in `audio_sources.json` is the record (§12.2); this table is the summary on 2026-12-13.
Replace them by the source rule above, the most-heard first: impacts and hits (every miss and hit near the
camera), the tracked engines, the battle bed, then launches and blasts.

| Set | Now (file) | Wanted |
| --- | --- | --- |
| `launch_missile` | the shoulder-launcher shots low-passed at 6 kHz (249298) | a missile's pop and motor roar |
| `launch_mlrs` | the same shots at 0.85x speed (249298) | a rocket leaving the rail: roar, whoosh |
| `launch_mortar` | the 100 mm gun's first 1.6 s, low-passed (252281) | a mortar tube's thoomp |
| `blast_small` | a stun grenade (693421) | a 40 mm HE burst |
| `blast_large` | the dynamite recording at 0.8x speed (251401) | a 120 mm mortar burst |
| `impact_soil`, `impact_asphalt`, `impact_foliage`, `impact_concrete`, `impact_plaster`, `impact_mud`, `impact_water` | foley: rock on dirt, a sledge on asphalt, breaking twigs, a sledge on brick, bricks hit together, a mud splat, a stick into water | bullets striking each surface |
| `impact_metal` | foley metal hit (182263); its other file, bullets on metal (116645), is real | bullets on a hulk |
| `hit_soft` | a soft punch and a hand slap on a sweater (483999, 333516) | a bullet hitting a man through cloth and kit |
| `hit_bounce` | foley metal hits (182263 high-passed, 406562) | a round glancing off armour, ricochet whine |
| `hit_pen` | a metal toolbox dropped (556648) | armour penetrated: a heavy slam |
| `engine_tracked_heavy` | a tracked bulldozer diesel (165199) | an MBT power pack |
| `engine_tracked_medium` | a grader diesel (165200) | an IFV diesel |
| `amb_battle_bed` | distant fireworks with far rifle shots mixed in (434225) | a distant battle |

Not stand-ins, though close: `launch_rocket` (a real shoulder launcher), `launch_howitzer` (a real 100 mm
artillery gun firing; the 0.8x variant deepens it towards a 155 mm), `blast_medium` (a real dynamite blast) and
`shot_agl`. One `shot_agl` file (163458) is a recording whose uploader does not say where it was made; it
passes §12.1 (no video is named) and is the first to drop when a Sonniss grenade launcher comes in. The levels
and cuts of all #802 files were checked as numbers only (nobody has listened yet): the PO's ear is the test of
whether a stand-in is good enough for the slice.

## 13. Realism vs fun
| Choice | Real | Ours | Why |
| --- | --- | --- | --- |
| Distance loss | 6 dB per doubling + air absorption | 4.8 dB per doubling + a low-pass | a fight 1 km away must still be heard on a 1 km map |
| Dynamic range | a rifle ~140–160 dB at 1 m, a 155 mm burst far more | level_db spans −14…+16 dB | speakers and ears: a limiter on the master, the gap is told by layers and low end |
| Speed of sound | 343 m/s | 343 m/s, cap 4 s | real; the cap only for far corners |
| Crack | heard hundreds of m from the path | within 20–40 m of the focus | a close-camera flavour, not a radar |
| Many shooters | every shot | one voice per 40 m cell per 0.15 s beyond 60 m | 50 rifles as 50 voices is noise (spike 04 §7.3) |
| Unseen shooters | heard where they are | heard muffled, ≥ 300 m, from the streak start | fog must hold (`hud.md` §8) |
| Unseen vehicles | engines heard first | silent | fog; a sim "heard contact" rule would come first (§17) |
| Incoming | heard only near the end, if at all | 2 s whistle near own men | `indirect-fire.md` §9: "get out of there" must be readable |
| Birds | silence after gunfire: plausible, not measured | silent within 1 s, back 30 s after a 20 s hold | the silence tells the player where the fight is |
| Deaths | cries | none | taste (§16) |

Kept **real**: crack-thump timing and order, the delay of every report and blast, low-pass with distance,
volley loudness growing slower than the shot count, MG reports as bursts, tracks loud only when moving.

## 14. Worked example: one step, heard
`combat-vfx.md` §9, step 4,210, camera 90 m, focus 120 m behind the ADC line, on the GPMG gunner S's line of
fire (S is 20 m in front of the focus, firing north at T 300 m away):
- `Shot(S→T, gpmg)` miss: `d₂(S) = 20`, `d_h = 21.93` (< 60 m: own voice, no volley), delay 0.064 s, close
  layer (21.95 < 40), `1 − 16 × log10(2.195) = −4.46 dB`. The focus is 20 m **behind** S: `s_c = −20`, no
  crack. Impact at M ≈ 320 m from the focus: beyond 150 m, no impact sound.
- `Shot(R→Q, rifle)` hit, R hidden: source point = 40 m before Q along the line; say that point is 200 m
  from the focus: `d_h = 200.2`, so distance `max(200.2, 300) = 300`: mid→far cross-fade at u = 0.5 (0.7071
  each), −23.63 dB, delay 0.875 s.
  Q's `hit_soft` at Q: Q is 130 m from the focus, beyond `max_m` 60: silent.
- `Impact(mortar_81, indirect)` 150 m from the focus: `blast_medium`, `10 − 16 × log10(15.027) = −8.83 dB`,
  delay 0.438 s, layers: 150.27 is in the mid layer (between [64, 96] and [400, 600]), debris at 1.038 s.
  Birds: disturbed (Impact within 400 m), m starts falling.

## 15. Tests (T-AUD; Unreal automation, pure functions)
Put the rules in pure functions (`ContentionAudio::*`, as `ContentionVfx` and `ContentionFog`), test them
with `audio.json` and `vfx.json` loaded. Tolerances ± 0.001 unless stated.
- **T-AUD-1 heard distance and delay.** (d₂ 300, h 90) → d_h 300.135, delay 0.8750; (0, 1,500) → 150.000,
  0.4373; (1,500, 90) → delay 4.0 (cap); (1,000, h 90, 30 m off: d₂ = 1,000.45) → d_h 1,000.490, delay 2.9169.
- **T-AUD-2 loudness.** level 0, d_h 300.13 → −23.64; level 12, d_h 1,200.03 → −21.27; any d_h ≤ 10 → level;
  a sound with `total_db` −40.01 is not started, −39.99 is; d_h > `max_m` is not started.
- **T-AUD-3 layers.** rifle bounds at d_h 300.13 → (0, 0.7059, 0.7084, 0); d_h 9 → (1, 0, 0, 0); tank bounds at
  1,200.03 → (0, 0, 1, 0); d_h 3,000 for rifle bounds → (0, 0, 0, 1); for every d_h in 0…5,000 step 1 the
  squares of the four gains sum to 1 ± 0.001.
- **T-AUD-4 low-pass.** d_h 9 → 20,000; 300.13 → 9,266 (± 1); 1,200.03 → 3,512 (± 1); 10,000 → 796 (± 1);
  50,000 → 600.
- **T-AUD-5 crack.** Shooter (0, 0), end (300, 0), rifle, t_f = 0.3333: focus (250, 10) → 0.3273; (−50, 5) →
  none; (5, 15) → none (s_e < 0); (310, 5) → 0.3692 (s_e 297.87 ≤ 300); (250, 25) → none (r_c > 20). Tank gun,
  end (1,200, 0), t_f 0.7273, focus (1,000, 30) → 0.9413. GPMG, end (600, 0), t_f 0.6 (capped, v = 1,000), focus
  (500, 12) → 0.5691. AGL → never (no `crack`).
- **T-AUD-6 volleys.** Six rifle Shots 400 m away in steps 30–32 (window 10), four in one cell, two in
  another → two voices: boost 3.010 (`volley`), 1.505 (`single`); a seventh in step 33 starts window 11; a Shot
  50 m away → its own voice; a hidden and a shown shooter in one cell → two voices; the voice's start time is
  the first Shot's t₀ + delay(mean point).
- **T-AUD-7 mix.** shots at h 400 → −3.181; impacts at 200 → −19.178; wind at 1,500 → −3; any category at h 5 =
  its close value, at h 3,000 = its operational value.
- **T-AUD-8 engines.** `adc_mbt` at 8.33 m/s steady → s 0.441, pitch 1.071, engine −1.59 dB, tracks 0 dB; at
  0 → pitch 0.85, engine −6, tracks silent; accelerating by 0.2 m/s in 0.5 s → +3 dB; a wheeled `truck` → chassis
  `wheeled_light`, no tracks voice.
- **T-AUD-9 birds.** A disturbance at t = 0 from m = 1: m(0.5) = 0.5, m(1) = 0, m(19.9) = 0, m(35) = 0.5,
  m(50) = 1; a second disturbance at t = 30 → m starts falling again; a Shot 260 m away (both points) → no
  disturbance.
- **T-AUD-10 budget.** 20 shot voices playing at −30 dB and a new one at −26 → replaces the quietest; at −28 →
  dropped; 17 due starts → the quietest is dropped; a `mortar_120` blast at −15 dB with `blasts` full of
  −10 dB voices still starts (never drop); an incoming whistle always starts.
- **T-AUD-11 fog.** A hidden rifle's Shot at a target 30 m from the focus is played from the streak start at
  distance 300 (layers, gain and delay as 300 m); a hidden enemy vehicle has no engine voice; a hidden enemy
  tube's `RoundLaunched` is silent; a blast is heard whatever the fog.
- **T-AUD-12 data.** `audio.json` loads; every `vfx.json` weapon class has an `audio.json` class entry
  (null allowed), every set named anywhere exists in `sets`; a missing set file logs once and plays nothing.

**Acceptance for the Unreal build (by ear, as #223 is by eye):** a capture of the map 01 battle
(`-ContentionAdvanceTo=512,520`) heard at close, tactical and operational heights: crack before thump near the
line; no "machine-gun wall" of identical shots; birds silent after the first burst and back after the
fight; the battle bed alone at the operational height with blasts carrying; `stat SoundWaves` never over 64
real voices, audio thread under 2 ms.

## 16. Taste calls (for the PO)
1. **No death cries, no screams** (matches no gore). Easy to add a `death` set later.
2. **Unseen enemy vehicles are silent**; real armour is heard first. A sim "heard contact" (master plan:
   sound as events) would let audio follow the sim instead.
3. **Unseen shooters sound muffled and at least 300 m away**, from the streak start, so sound never beats the fog.
4. **Birds fall silent under fire** and come back 50 s after the last nearby shot (20 s hold + 30 s): not
   measured anywhere; chosen because the silence is readable.
5. **Cracks only within 20–40 m of the focus** (real: hundreds of metres).
6. **Softer distance loss** (4.8 dB per doubling) so distant fighting carries.
7. **Free licences only, no CC-BY** (no credits screen yet); Sonniss files never in git.

## 17. Not in this spec
Unit voice lines and radio chatter (needs voice talent or TTS; spike 04: placeholders later), UI and toast
sounds (`hud.md` §11), music, helicopters and drones, weather sounds (rain, thunder delayed by the same
scheduler; with #331), building collapse (with `BuildingDamaged`, #297), burning wrecks and ammunition
cook-off (#151), reverb zones for villages and woods (Audio Gameplay Volumes, spike 04 §7.3), a "heard
contact" sim rule, per-faction weapon sounds (one set per class for now).

## 18. Build order
1. **Unreal (#353):** loads `audio.json`, implements §2–§11 with the tests of §15, imports the
   first files from §12.3 and Sonniss into Perforce, and updates `audio_sources.json` (`imported`,
   `content_path`) in the same PR (the unreal lane asks design for data edits or the lead allows that file).
2. **Validator (lead, #352):** wire `audio.json` and `audio_sources.json` into
   `tools/data/validate.py` with the cross-checks listed there, before or with step 1.
3. Later: weather (#331) drives wind; #149 events replace the armour stop-gap (§6); #196 smoke shells (§7.2).
