# Weather and visibility: fog, mist, rain and blast dust as sim state (v1: #913 designed; issues in §11; the slice opens in lifting fog, #1066, §9.4)

*The weather of a battle is sim data: a scenario names a starting preset (clear, haze, mist, fog, dense fog,
rain, heavy rain) and timed changes; every rule that reads sight reads it. Fog and rain cut how far anyone
sees, change how long smoke hangs, and a shell's burst raises a short cloud of dust that blinds like thin
smoke. Unreal draws the fog, rain and dust from the same numbers, so the picture never hides what the sim
shows (CLAUDE.md golden rule 3). Numbers: `data/combat_rules.json` → `weather` and `blast_dust` (§2).
Research, real values and sources: `docs/research/48-weather-visibility.md`. Built in the sim (#937, #938,
#939); not yet drawn (#940). §11 lists the issues.*

Design aim: **weather changes where the fight happens, not who wins it.** In fog the long sight lines close:
tanks and machine guns lose their reach, infantry can cross ground that would kill them on a clear day, and
the mortar loses its eyes beyond the fog. Mist is a lighter version of the same. Rain cuts sight a little
and washes smoke and dust out of the air. A barrage leaves the target position blind for seconds, which is
what makes fire and manoeuvre with a mortar work. **Realistic in shape** (the presets use real visibility
classes), **fun first** in three places called out below: opacity grows linearly with distance, weather
blinds thermal sights like eyes, and there is no wind.

What it is not (v1): no night, no wind, no mud or snow on the ground (mobility), no random weather, no
thermal advantage. §10 lists them.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks (`combat.md`, Terms) |
| preset | one named weather in `combat_rules.json` → `weather.presets` (§2.1) |
| schedule | a scenario's `weather` block: a starting preset and timed changes (§3) |
| `sight_m` | the distance at which the weather alone blocks sight; absent = no limit (§2.1) |
| `k(t)` | the weather's opacity per metre at tick t: `1 / sight_m`, or 0 for a preset without `sight_m`; between presets it changes linearly (§3.2) |
| `ms(t)`, `md(t)` | the smoke and dust life multipliers at tick t (§3.2) |
| dust cloud | a cloud of `combat.md` §6.2 made by an indirect HE burst (§5), with its own density, cap and layer |
| `smoke(c)`, `dust(c)` | the smoke density and the dust density of cell c this tick (`combat.md` §6.2; §5.2) |

## 2. Data
### 2.1 `combat_rules.json` → `weather`
```json
"weather": {
  "doc": "...",
  "presets": {
    "clear":      {"smoke_life_mult": 1.0,  "dust_life_mult": 1.0},
    "haze":       {"sight_m": 2000, "smoke_life_mult": 1.0,  "dust_life_mult": 1.0},
    "mist":       {"sight_m": 1000, "smoke_life_mult": 1.25, "dust_life_mult": 1.0},
    "fog":        {"sight_m": 300,  "smoke_life_mult": 1.5,  "dust_life_mult": 1.0},
    "dense_fog":  {"sight_m": 120,  "smoke_life_mult": 1.5,  "dust_life_mult": 1.0},
    "rain":       {"sight_m": 2000, "smoke_life_mult": 0.8,  "dust_life_mult": 0.5},
    "heavy_rain": {"sight_m": 600,  "smoke_life_mult": 0.6,  "dust_life_mult": 0.25}
  }
}
```
| Key | Range | Meaning |
| --- | --- | --- |
| `presets` keys | `^[a-z][a-z0-9_]*$` | the names scenarios use. `clear` is listed so a schedule can return to it |
| `sight_m` | 50–20,000, optional | weather opacity on a ray of length L metres is `L / sight_m` (§4). Absent: 0 |
| `smoke_life_mult` | 0.25–4 | `life_s` and `fade_s` of every smoke cloud made while it holds × this (§4.3). Not `build_s` |
| `dust_life_mult` | 0.25–4 | the same for blast dust clouds (§5) |

**Why these values.** `sight_m` is the real meteorological optical range of the weather class (research
§1): mist is visibility of 1 km or more, fog is under 1 km, the UK warns of fog below 180 m. Rain's values are our estimate: the fitted
rain-visibility curves differ between studies (research §1). The picture is drawn at real scale, so the sim's distance is the one the player sees
(§7). `smoke_life_mult`: smoke hangs low and long in the still, damp air of mist and fog and is washed out
by rain. `dust_life_mult`: wet ground throws up mud, not dust. These four are our judgement, not measured
(research §1).

### 2.2 `combat_rules.json` → `blast_dust`
```json
"blast_dust": {
  "doc": "...",
  "density": 0.4,
  "max_clouds": 48,
  "no_dust_terrain": ["marsh", "water"],
  "weapons": {
    "mortar_81":         {"radius_m": 6,  "build_s": 1,   "life_s": 12, "fade_s": 8},
    "mortar_120":        {"radius_m": 8,  "build_s": 1,   "life_s": 15, "fade_s": 10},
    "mortar_120_guided": {"radius_m": 8,  "build_s": 1,   "life_s": 15, "fade_s": 10},
    "rocket_122":        {"radius_m": 8,  "build_s": 1,   "life_s": 15, "fade_s": 10},
    "howitzer_152":      {"radius_m": 10, "build_s": 1.5, "life_s": 20, "fade_s": 12},
    "howitzer_155":      {"radius_m": 10, "build_s": 1.5, "life_s": 20, "fade_s": 12}
  }
}
```
| Key | Range | Meaning |
| --- | --- | --- |
| `density` | (0, 1] | a dust cloud's peak density (smoke: 1). §5.2 |
| `max_clouds` | 1–256 | dust clouds alive or waiting at once; one more removes the oldest **dust** cloud. Separate from `smoke.max_clouds` |
| `no_dust_terrain` | `terrain.csv` ids | a burst whose cell has this terrain raises no dust |
| `weapons` keys | `he.weapons` ids with `delivery` `indirect` | which bursts raise dust. A weapon not listed raises none |
| `radius_m`, `build_s`, `life_s`, `fade_s` | as `smoke` clouds (`combat.md` §6.1; schema `smokeCloud`) | the cloud's shape and life. `radius_m` even; `build_s + fade_s ≤ life_s` |

Direct HE (tank guns, the grenade launcher) is not listed: its dust stays cosmetic (§5.4).

**Why these values.** 81 mm: a disc 14 m across (the `vfx.json` dust ring is 12 m), thick enough to block a
ray through its middle for about 6 s, gone after 12 s (§5.4). Larger shells, larger and longer clouds.
Real artillery dust was measured for tens of seconds (research §1); **fun first:** ours is shorter, so a
barrage blinds a position while it lands and a little after, and the fight resumes.

### 2.3 Scenario files → `weather` (optional)
```json
"weather": {"start": "mist", "changes": [{"at_s": 600, "to": "fog", "over_s": 120}]}
```
| Key | Range | Meaning |
| --- | --- | --- |
| `start` | a preset key | the weather at tick 0 |
| `changes` | 0–16 entries, optional (absent = none) | in time order |
| `at_s` | ≥ 0 | when the change starts |
| `to` | a preset key | the weather it changes to |
| `over_s` | ≥ 0 | how long the change takes; 0 = at once |

Rules (each a load error): `start` and every `to` are preset keys; for consecutive changes i and i + 1,
`at_s[i] + over_s[i] ≤ at_s[i+1]` (no change starts before the last one has finished; equal is allowed).
The sim's loader checks the same rule on the rounded ticks of §3.1 as well, `T_i + D_i ≤ T_{i+1}` (PR #1086),
because §3.2 starts a change from the value the last one finished at. The two forms differ only for times
finer than a tick (`at_s` 0.025, `over_s` 0.025, next `at_s` 0.05: equal in seconds, 1 + 1 > 1 in ticks).
**Write every `at_s` and `over_s` as a whole number of 0.05 s ticks** (whole seconds always are); the
validator checks the tick form too (#1087, PR #1096).
A scenario without `weather` has no weather: every value is as for a preset with no `sight_m` and both
multipliers 1 (the same as `clear`), and nothing about the world changes (§8.3). Battle files of the
campaign (`campaign-battles.md`) get the same block later (§10).

**The slice opens in weather fog that lifts (#1066, §9.4).** `scenario_slice.json`:
```json
"weather": {"start": "fog", "changes": [{"at_s": 0, "to": "mist", "over_s": 120},
                                        {"at_s": 120, "to": "haze", "over_s": 240}]}
```
Fog (sight 300 m) thins to mist (1,000 m) over the first two minutes, mist to haze (2,000 m) from 2:00 to
6:00, and haze holds for the rest of the battle. One preset step at a time, each over minutes, as the PO asked
on 2026-12-15 (§9.3). (Weather fog, not fog of war: hidden enemies stay hidden in every weather, §6.)

## 3. The schedule
### 3.1 Ticks
`T_i = round(at_s[i] × 20)`, `D_i = round(over_s[i] × 20)`. A change is **under way** for
`T_i ≤ t < T_i + D_i` and **done** from `T_i + D_i` on (so a change with `D_i = 0` is done at `T_i`).

### 3.2 Values at tick t
Each preset gives three numbers: `k = 1 / sight_m` (0 without `sight_m`), `ms = smoke_life_mult`,
`md = dust_life_mult`. Every one of the three follows the same rule. With `x(P)` the number of preset P:
```
x = x(start)
for each change i in order:
    if t >= T_i + D_i:   x = x(to_i)                                   # done
    elif t >= T_i:       x = x + (x(to_i) − x) × (t − T_i) / D_i;  stop  # under way (D_i > 0 here)
    else:                stop
```
`x` on the "under way" line is the value before change i (the previous change is done, §2.3). Scalar
maths, one division; the inputs are integers and data, so every platform gets the same bits.

**k changes linearly, not `sight_m`.** Fog thickening is density growing, and density is k. Halfway from
mist (k = 0.001) to fog (k = 1/300 ≈ 0.00333): k = 0.00217, sight ≈ 462 m (not 650 m).

### 3.3 Read API and command line
- `World::weather()` (const): `k`, `ms`, `md` at the current tick; `sight_m` = `1 / k` (or "none"), the
  current preset name (the `to` of the last change started, else `start`), and the next change (its
  `to`, `T_i`, `D_i`) or none. For the HUD (§6).
- `simcli --weather <preset>` replaces the scenario's schedule with `{"start": <preset>}` (unknown name:
  error, exit 2). The game's `-ContentionWeather=<preset>` does the same (§7.5). Both are for tests,
  soaks and look work; the player's battle uses the scenario's block.

## 4. What weather does to sight
### 4.1 The LOS term (adds to `combat.md` §1.2 and §6.6)
For two cells A ≠ B with centres L metres apart (`L = 2 × sqrt(dx² + dy²)`, as `los.cpp` computes it):
```
weather(A, B) = k(t) × L
opacity       = (built terms: terrain, features, smoke, dust §5.2) + weather(A, B)
```
- A = B: 0, as built. Symmetric, as built (L is the same both ways).
- With or without a grid: the term needs only the two cells. (Today `losOpacity` returns 0 without a grid;
  the weather term is added after it, in `World::sightOpacity`.)
- k = 0 (no weather or a preset without `sight_m`): the term is exactly 0 and the built opacity's bits are
  unchanged.

### 4.2 Which rules read it
The term is added in `World::sightOpacity`, the call that already adds smoke, so it reaches exactly the
rules that read smoke:

| Rule | Effect of weather |
| --- | --- |
| spotting (`combat.md` §2.1) | `R × (1 − min(opacity, 1))`: in the open, a target is seen out to `L* = R / (1 + R × k)` (§4.4) |
| engaging (§2.3) | opacity ≥ 1 drops the target: nobody shoots beyond `sight_m` |
| hit chance (§3.3, §3.6) | `p × (1 − min(opacity, 1))`: a shot at half of `sight_m` hits half as often |
| observed point (`indirect-fire.md` §1; `combat.md` §2.6) | within `eye` **and** opacity < 1: in fog nothing beyond `sight_m` is observed |
| missile guidance (`missile.cpp`) | the guided missile loses its target where the gunner's sight is blocked |
| smoke on the move, the "screened" check (`drills.md` §5) | a crossing the threat cannot see is already screened: no smoke thrown |
| HUD LOS rays and `sightBlocked` | as above |

Not read by **cover choice** (`World::coverRank`, `formations.md` §11): it calls the grid-only walk, as for
smoke ("smoke is not cover", `combat.md` §6.6). Weather is not cover either: a man in fog is no harder to
hit with a shell, and taking cover still looks for the hedge.

**Fun first:** opacity grows linearly with distance (real contrast falls exponentially, research §1). At
half of `sight_m` a target is half as visible (real: about a fifth), so in fog the fight moves in to
100-200 m but does not stop. **Fun first:** weather blinds every sight alike, thermals included (as smoke
does, `combat.md` §6.6); thermals that see further in mist are a later rule (§10).

### 4.3 Smoke life (adds to `combat.md` §6.2)
When a smoke cloud is made (grenade, discharger, smoke shell; `addCloud` and `addShellCloud`), at tick t:
```
lifeTicks = max(1, round(life_s × ms(t) × 20))
fadeTicks = max(1, round(fade_s × ms(t) × 20))
buildTicks as built (build_s is not scaled)
```
The cloud keeps these for its whole life: a later change of weather does not touch clouds already made.
With `ms` = 1 the ticks are the built ones (`life_s × 1` is exact). A cloud made while a change is under way
takes the lerped `ms(t)`.

### 4.4 Worked examples (map 01 scale, open ground, no features)
`L* = R / (1 + R k)` is where `R (1 − L k) = L`, the spotting range in the open under weather alone. `R` is the
built range of `combat.md` §2.1 (observer's eye × signature × posture × (1 − concealment)).

| Target (seen by infantry, eye 400) | R clear | haze or rain 2,000 | mist 1,000 | heavy rain 600 | fog 300 | dense fog 120 |
| --- | --- | --- | --- | --- | --- | --- |
| infantry, still (× 0.6) | 240 | 214 | 194 | 171 | 133 | 80 |
| infantry, moving (× 1.0) | 400 | 333 | 286 | 240 | 171 | 92 |
| infantry, firing from a hedge (× 2.0 × 0.4) | 320 | 276 | 242 | 209 | 155 | 87 |
| MBT, moving (× 2.5) | 1,000 | 667 | 500 | 375 | 231 | 107 |

Read: in mist a tank is seen at half the range, in fog at under a quarter; a still rifleman only loses a
fifth in mist, but in fog the whole fight comes inside 170 m. Dense fog is a knife fight (90 m).

- **Hit chance in fog** (sight 300): a rifle shot at 150 m loses `1 − 150/300` = half its chance on top of
  the built range fall-off; at 60 m it keeps 80 %.
- **The mortar in fog:** the Pathfinders (eye 600) observe only points closer than 300 m (opacity < 1);
  in clear weather out to 600 m. The guided mortar's final spread needs an observer within 300 m of the
  target.
- **A change under way:** mist (k 0.001) to fog (k 0.00333) over 120 s from 600 s: at 660 s, k = 0.00217
  (sight 462 m); a moving rifleman is seen at 400 / (1 + 400 × 0.00217) = 214 m.
- **Smoke in fog:** a grenade's cloud thrown in fog lives 60 × 1.5 = 90 s (1,800 ticks), fading over the
  last 22.5 s (450 ticks); in heavy rain 36 s (720 ticks), fading over 9 s (180 ticks).

## 5. Blast dust
### 5.1 When a burst raises dust
In `World::landRound` (`indirect-fire.md` §3.6), for a round with `shell = HE` whose weapon is a key of
`blast_dust.weapons`: after the blast, the ranging count and before the `Impact` event, if the terrain of
cell(I) is not in `no_dust_terrain`, add one **dust cloud** with centre cell(I), `startTick = tick + 1`
and, at the current tick t:
```
rc         = radius_m / 2
buildTicks = max(1, round(build_s × 20))
lifeTicks  = max(1, round(life_s × md(t) × 20))
fadeTicks  = max(1, round(fade_s × md(t) × 20))
```
- No RNG draw. A burst on a building cell raises dust (plaster and brick); in water or marsh none.
- A smoke round (`shell = Smoke`) raises no dust: it makes its smoke cloud as built.
- Direct HE (`fireHe`: cannon, grenade launcher) raises none (§5.4).
- The cap: if the dust clouds alive or waiting number `max_clouds` already, the dust cloud with the lowest
  id is removed first. A waiting cloud (its `startTick` still ahead, like every new cloud for one tick)
  counts and can be the one removed, exactly as the built smoke cap counts waiting clouds (`combat.md` §6.2). Dust clouds do not count toward `smoke.max_clouds`, and a new smoke cloud never
  removes a dust cloud (the built cap counts and removes smoke clouds only).
- Dust clouds live in the built cloud list (one id counter, id order) with a new source `Dust` and the
  weapon index, so the list, the removal at `a ≥ lifeTicks` and the read API work as built.

### 5.2 Density and the layers
A dust cloud's density is `d(a) = blast_dust.density × min(fadeTicks, lifeTicks − a) / fadeTicks`, and
its radius `r(a)` as built. Step 1b (`combat.md` §6.7) rebuilds two layers:
```
smoke(c) = max over active smoke clouds covering c of d(a)    # as built
dust(c)  = max over active dust clouds covering c of d(a)
seen(c)  = max(smoke(c), dust(c))
```
**The LOS walk reads `seen(c)` where it read `smoke(c)`** (intermediate cells and the half-weighted end
cells of `combat.md` §6.6, same `smoke.opacity_per_m`), with one exception, §5.3. Overlapping clouds do not
add up, smoke or dust. Dust is not cover (as smoke).

### 5.3 The observer sees the fall of shot
The **observed** check (`indirect-fire.md` §1: adjusting rounds, a guided round's final spread, the ranging
count) reads `smoke(c)` only (plus the weather term of §4.1): **dust does not hide a point from its observer.** An observer adjusting fire
watches the bursts; the dust column is the burst. Without this exception a tube's own dust blinds its
observer for the next round: measured, it cut the observed share of launches (guided mortar 30 → 26 %, EDP's mortar 24 → 19 %, §9.2). Smoke still blinds
the observer as built (T-SMK-8).

### 5.4 Worked example: one 81 mm burst
Burst at cell (100, 100) on open ground, clear weather; `rc` 3, build 20, life 240, fade 160 ticks; ages from
`startTick` (the tick after the burst).

| Age (ticks) | `r` (cells) | `d` | Ray straight through the middle (7 cells at full size) |
| --- | --- | --- | --- |
| 0–5 | 0 | 0.4 | 1 cell: 0.2 |
| 6–12 | 1 | 0.4 | 3 cells: 0.6 |
| 13–18 | 2 | 0.4 | 5 cells: 1.0: **blocked** |
| 19–80 | 3 | 0.4 | 7 cells: 1.4 |
| 125 | 3 | 0.2875 | 1.006: blocked |
| 126 | 3 | 0.285 | 0.9975: clear, visibility × 0.0025 |
| 200 | 3 | 0.1 | 0.35 |
| 240 | removed | – | 0 |

(Each intermediate cell adds `0.25 × 2 × d`; r(a) = floor(3 × min(a + 1, 20) / 20).) An 81 mm burst blinds a
line straight through its middle from 0.7 s to 6.3 s after it lands; a ray through the edge row (one cell
of dust) only takes 0.2. A ten-round mission at 4 s intervals keeps an MG position blind for most of 40 s
if the rounds land close, and not at all if they scatter 50 m.

**Direct HE stays cosmetic** (cannon, `agl_40`): its burst is small (`vfx.json` column 3 m / 3 s for a tank
round) and, as sim dust, would blind the tank's own next shot at the same target. Its dust is drawn within
the §7.3 rule.

## 6. What the player sees: HUD (adds to `hud.md`)
- **Weather readout** (top bar, beside the clock): the preset name and `sight N m` (rounded to 10 m), or
  nothing for no weather or a preset without `sight_m`. While a change is under way: `mist → fog, sight
  462 m`. A change starting in the next 60 s: `fog in 0:45`.
- **Sight ring** (`ContentionHUDOverlays.cpp`, today `soldierEye`): the radius becomes
  `eye × S / (eye + S)` with `S = sight_m` (the eye unchanged without weather): the range at which a
  moving man in the open is seen (§4.4).
- **Fire mission "observed" preview** (`ContentionFireMission.cpp` `ObservedByRange`, today
  `distance ≤ eye`): `distance ≤ min(eye, sight_m)`. Still a hint; the sim decides.
- **Fog of war unchanged:** an enemy not spotted is not drawn (`hud.md` §8). Weather only changes who is
  spotted.

## 7. What Unreal draws (golden rule 3)
The rule: **the picture may show less than the sim lets the player see only where the HUD still marks it,
and never more.** Unspotted enemies are not drawn at all (fog of war), so drawn fog cannot reveal anything;
the risk is the other way, fog or dust drawn so thick that it hides an own or spotted unit the sim shows.

### 7.1 Height fog from the weather
Exponential height fog driven by `World::weather()` each frame:
- **Ground extinction:** at most `σ0 = k(t)` per metre (1 / `sight_m`) at 2 m above the ground. Then the
  drawn transmittance along the ground, `exp(−k L)`, is never below the sim's visibility factor
  `1 − k L` (true for every L), so nothing the sim shows is drawn hidden by the weather alone. A target at
  `sight_m` is drawn at 37 % contrast, at 3 × `sight_m` at 5 %: the fog reads.
- **Height falloff:** density falls to 1/e every `H` metres of height: fog, mist and dense fog `H` = 20 m
  (radiation fog lies in the low ground), haze `H` = 300 m, rain and heavy rain `H` = 200 m (rain fills the
  air). Starting values; the Unreal lane converts to the engine's fog parameters and measures (T-WX-U1).
- **Readable from the game camera:** at the fixed shots `rts150` and `close40`, the focus point's drawn
  transmittance is at least 0.6 in every preset. If a preset fails it, lower `H`, never `σ0`'s cap (the
  horizontal look along the ground is the sim's truth).
- **Colour and light:** fog colour and sun dimming per preset are look values (`vfx.json` → `weather`, added
  by the Unreal issue, not the sim). The sun, sky and time of day stay #331's presets.

### 7.2 Rain
Rain particles near the camera, wet ground and puddle sheen (`vfx.json` → `weather`: rain rate, wetness)
for `rain` (light) and `heavy_rain` (full). The particles are drawn in a volume around the camera, never as
a curtain at the ground between units. The fog of §7.1 already carries rain's sight loss.

### 7.3 Smoke and dust that the sim does not block
Every smoke and dust cloud of the sim is drawn as built (`combat.md` §6.8: one volume per cloud inside its
footprint, opacity ∝ `d`). A dust cloud's footprint is its disc (`2 r + 1` m), its peak opacity ∝
`blast_dust.density`.
Everything else that looks like smoke or dust is cosmetic (direct-HE bursts, the dirt column above a sim
dust cloud, muzzle haze, impact dust, burning wrecks #907, burning buildings #714, collapse dust): **below
4 m above the ground it may add at most 0.3 opacity on any line between two units, except inside a sim
cloud's footprint or a cell that already blocks (a building, a hulk).** Above 4 m it may be as thick as the
look needs (a rising column, a wreck's plume). Example: the #904 shell burst's lingering hang may be dense
within the 7-cell disc of an 81 mm dust cloud for its life; outside it, or after the cloud is gone, thin.

### 7.4 Before the sim builds it
Until S-WX1/S-WX2 (§11) land, the sim has no weather and no dust clouds: any fog drawn must keep
`σ0 ≤ 1 / 3,000` (a light haze; `lowsun` today is a look preset of #665) and all blast dust is cosmetic under
§7.3. #331's `dusk_rain` look may show rain particles and wet ground but not fog thicker than that.

### 7.5 Command line
`-ContentionWeather=<preset>` (the game) passes the preset to the sim's world config (§3.3) and the drawing
follows. A debug overlay `Contention.Debug Dust 1` tints cells with `dust(c) > 0` (alpha = `dust(c)`), as
the smoke overlay does.

## 8. Order of a tick, state, hashes
### 8.1 Order (adds to `combat.md` §5 and §6.7)
- 1b. Smoke step: remove expired clouds (smoke and dust, id order); rebuild `smoke(c)` and `dust(c)`.
- 2.–5. Every opacity read uses `k(t)` of the current tick (a pure function of the schedule and the tick)
  and `seen(c)`; the observed check uses `smoke(c)` (§5.3).
- 5b. Indirect impacts: dust clouds are added (§5.1), active from the next tick.
- Commands (step 1): smoke clouds made by orders take `ms(t)` of the current tick.

### 8.2 State
- **The schedule** joins the world config (a `WeatherConfig`, optional, like `VictoryConfig`): the start
  preset's three numbers and each change's tick, duration and three numbers. Its content hash goes into
  `World::stateHash()` **only when the config is present**, so a world without weather keeps its hash.
- `k`, `ms`, `md` are derived from the schedule and the tick: not stored, not hashed.
- **Dust clouds** are clouds in the hashed list (`source` Dust, weapon, every built field). `dust(c)` is
  derived (not hashed), as `smoke(c)`.
- The `weather` and `blast_dust` blocks join `DataTables::contentHash()` once the sim reads them.

### 8.3 What moves the reference hashes
- **S-WX1 (weather):** no reference run has a schedule, so behaviour is unchanged; only the data hash
  moves (the new block in the content hash). Every `--data` run's hash moves once.
- **S-WX2 (dust):** every run with indirect HE fire changes behaviour (slice, mortar duel, the map 01
  battle file, Brodek Vale's valley scenario if its AI fires mortars). Runs without indirect HE: only the
  data hash.
- **The slice's schedule (#1066):** the two reference runs that load `scenario_slice.json` move, slice
  `7eec3d62e9432752` → `10cc8d939d4da23d` and breach `6cc9cbc32857826e` → `49c1e5a57e2b9c17` (the
  schedule joins `stateHash()`, §8.2); the other eleven hold (stock `simcli` of main `a9baa41`).

## 9. Measured (§9.1-§9.3 on a prototype, §9.4 on the built sim)
Scratch copy of simcore on main `123913b` with environment switches for each rule
(a scratch prototype outside the repo, not in git), slice AI vs AI, seeds 1-600, 36,000
ticks, 22 games at a time. With every switch off the prototype's hashes equal the base build's (seeds
1-22). ADC share = ADC wins of decided games; the slice's band is 44-52 % (`slice.md` §9).

### 9.1 Weather (no dust)
Each row is the whole battle under one preset's `sight_m` (no change during the game; smoke life × 1).
600 of 600 hashes change in every row.

| `sight_m` | ADC wins | EDP wins | ADC % of decided (95 % ±4.0) | winners changed vs clear | median end (min) |
| --- | --- | --- | --- | --- | --- |
| none (clear, base) | 297 | 303 | 49.5 | – | 16.0 |
| 2,000 (haze, rain) | 333 | 267 | 55.5 | 264 | 16.0 |
| 1,000 (mist) | 309 | 291 | 51.5 | 260 | 15.6 |
| 600 (heavy rain) | 296 | 304 | 49.3 | 253 | 15.9 |
| 300 (fog) | 320 | 280 | 53.3 | 253 | 15.9 |
| 120 (dense fog) | 274 | 326 | 45.7 | 287 | 15.8 |

What changes in the fight (means over seeds 1-66, same prototype):

| Setting | shots | hits | hit % | kills | mortar launches | kills by MBTs |
| --- | --- | --- | --- | --- | --- | --- |
| clear | 1,221 | 177 | 14.5 | 110 | 87 | 25.2 |
| haze 2,000 | 1,355 | 198 | 14.6 | 109 | 77 | 26.0 |
| mist 1,000 | 1,498 | 218 | 14.5 | 110 | 70 | 29.5 |
| heavy rain 600 | 1,542 | 199 | 12.9 | 107 | 68 | 27.9 |
| fog 300 | 1,849 | 204 | 11.0 | 109 | 61 | 25.9 |
| dense fog 120 | 2,325 | 203 | 8.7 | 107 | 54 | 23.7 |

### 9.2 Blast dust (clear weather)
| Run | ADC wins | EDP wins | ADC % of decided (95 % ±4.0) | winners changed vs base | median end (min) |
| --- | --- | --- | --- | --- | --- |
| base (no dust) | 297 | 303 | 49.5 | – | 16.0 |
| dust, observed check reads dust too | 314 | 286 | 52.3 | 215 | 15.8 |
| **dust, observed check reads smoke only (§5.3, shipped)** | 297 | 303 | 49.5 | 190 | 15.8 |
| as shipped plus dust from direct HE (cannons, 6 m, 10 s / 6 s) | 293 | 307 | 48.8 | 210 | 16.0 |

600 of 600 hashes change in each dust row. Share of indirect launches that were observed at launch
(seeds 1-200; ADC's only tube in the slice is the guided mortar, EDP's the 120 mm):

| Run | ADC guided mortar | EDP 120 mm mortar |
| --- | --- | --- |
| no dust | 1,542 / 5,083 (30 %) | 2,748 / 11,491 (24 %) |
| dust, observed check reads dust | 1,324 / 5,155 (26 %) | 2,227 / 11,675 (19 %) |
| dust, smoke only (shipped) | 1,586 / 4,985 (32 %) | 2,754 / 11,367 (24 %) |

### 9.3 What this means
- **Weather moves the fight, not the result.** In fog the battle fires 50 % more shots at 11 % instead of
  14.5 % hits (dense fog: nearly twice the shots at 8.7 %), mortars fire about 30 % fewer rounds (61 against
  87), and the kills are the same (107-110). The slice is decided by the race for its three points
  (seed 5 takes them at the same ticks in clear, fog and dense fog: ridge 3,082, farm 3,981, village 6,803) and the
  ticket bleed after it, so every preset ends at about 16 min. ADC's share swings 45.7-55.5 % with no
  trend in `sight_m`: with 250-290 of 600 winners changing, a ±6 point swing is what a re-roll of the
  seeds does (the difference of two independent 600-seed shares has a 95 % range of about ±5.7 points). **No preset is
  a balance lever.** §9.4 corrects this for the opening of today's slice: on 1,800 seeds, fog still
  thinning after 2:00, when the first contacts begin, costs ADC 4-5 points, because it takes away the
  long-range opening exchange ADC wins.
- **Taste call, answered by the PO on 2026-12-15:** asked whether the slice should play in mist or start in
  fog that lifts ten minutes into the battle, the PO set the rule for all weather: gentle and dynamic, a
  fog lifts or rain eases over minutes, one preset step at a time. The slice opens in fog that lifts (the
  lead's reading of his example). Weather fog is not fog of war. Schedule: §2.3; its soak: §9.4 (#1066).
- **Dust as shipped is neutral** (49.5 %, 190 winners changed: the same 297 / 303 split by coincidence of a
  re-roll). Without the §5.3 exception dust cut the observed share of launches (ADC's guided mortar 30 → 26 %,
  EDP's mortar 24 → 19 %) and tilted 2.8 points to ADC; with it, both sides' observed shares
  are back to the no-dust values. Dust from direct HE changes little (48.8 %) but would blind a tank's
  next shot at its own target: kept cosmetic (§5.4).

### 9.4 The slice's schedule (#1066), main `a9baa41`
Built sim this time (S-WX1 #938 and S-WX2 #939 merged, dust on): `simcli` of main `a9baa41` with a scratch
patch that only prints (each match's first direct shot: its tick and the shooter-to-target range; kills
credited to each side before 4:00 and 8:00); its seed-1 hashes equal the stock build's. Each schedule is a
`weather` block in a data copy's `scenario_slice.json`. `--scenario slice --ticks 36000 --ai 0,1`, seeds
1-1,800, every match decided. Band 44-52 % (`slice.md` §9); a 1,800-seed share's 95 % range is ±2.3 points.

| Schedule (start; each change: to, from-to) | ADC / EDP | ADC % (seeds 1-600 / 601-1,200 / 1,201-1,800) | winners changed vs none | median end tick | first shot tick, median (quartiles) | its range m, median (quartiles) |
| --- | --- | --- | --- | --- | --- | --- |
| none (main) | 865 / 935 | 48.1 (45.7 / 49.0 / 49.5) | – | 19,120 | 4,570 (2,525-6,215) | 485 (204-605) |
| A: fog; mist 2:00-5:00; haze 5:00-8:00 | 776 / 1,024 | 43.1 (44.7 / 43.7 / 41.0) | 807 | 18,880 | 5,614 (5,148-6,328) | 293 (198-348) |
| C: fog; mist 0:00-3:00; haze 3:00-6:00 | 789 / 1,011 | 43.8 (45.2 / 40.7 / 45.7) | 798 | 18,920 | 5,370 (4,994-6,300) | 320 (194-392) |
| B: mist; haze 2:00-6:00 | 836 / 964 | 46.4 (46.0 / 45.7 / 47.7) | 767 | 18,920 | 5,365 (4,798-6,300) | 316 (194-364) |
| **D: fog; mist 0:00-2:00; haze 2:00-6:00 (shipped)** | 836 / 964 | 46.4 (46.0 / 45.7 / 47.7) | 767 | 18,920 | 5,365 (4,798-6,300) | 316 (194-364) |

1,800 of 1,800 hashes change in every weather row. Means per match:

| Schedule | shots | hits | kills | indirect launches | kills by ADC / EDP before 4:00 (seeds 1-600) | before 8:00 (seeds 1-600) | ADC takes the village first (of 1,800) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| none | 1,634 | 214 | 105.4 | 92.5 | 3.26 / 1.88 | 37.75 / 40.41 | 448 |
| A | 1,893 | 235 | 105.1 | 76.7 | – | – | 287 |
| C | 1,800 | 224 | 105.0 | 79.2 | 0.06 / 0.08 | 37.98 / 40.53 | 305 |
| B and D | 1,757 | 218 | 105.0 | 78.9 | 0.13 / 0.09 | 38.37 / 40.20 | 334 |

- **D is B.** The two differ only before 2:00 (fog thinning to mist against mist), and every number the run
  prints is the same in all 1,800 matches (winner, end tick, shots, hits, kills, launches, point captures,
  first shot); only the hash differs (the schedule is hashed, §8.2). Under mist the earliest first shot of
  1,800 matches is at tick 4,340 (3:37), so in AI vs AI the fog of the first two minutes is a look. A player
  can use it: his men cross the first fields unseen.
- **What the weather does to the opening.** In clear weather the first shots come early and long (230 of
  1,800 matches fire before 2:00 and 757 before 3:00, median range 485 m): vehicles and the recon team see
  across the fields and down the road (#499), and ADC wins that exchange, 3.26 kills to 1.88 before 4:00.
  With mist or fog nobody fires before 3:37 and the first shots come at about 300 m, so contact moves
  from 3:48 to 4:28 (median) and closes in; the kills by 8:00 are the same in the rows measured.
- **Why fog through the first contacts costs ADC.** Without its opening exchange ADC reaches the village
  first less often (448 of 1,800 matches, 334 in B and D, 287-305 in A and C), and the village decides the
  match as before: ADC wins 90-94 % of the matches where it takes the village first and 34-36 % of the
  rest, in every row. A and C still have fog thinning after 2:00, when the first contacts begin; both
  land below the band on 1,800 seeds (43.1, 43.8). B and D have mist by then: 46.4 %, inside the band on
  every set, 1.7 points under no weather.
- **Decision: D ships** (§2.3). It opens in fog as the PO asked, plays the same battle as the mist start,
  and keeps the slice in its band. Fog that lasts past 2:00 would need a balance change to
  ADC to ship, and the slice's balance is not reopened for a look. Haze from 6:00 is the end state: the sun
  coming out in a 16-minute battle; haze against clear after 6:00 was not measured on its own.
- **Realism, fun first:** a real morning fog clears over the morning, not in minutes (research §5); ours
  thins in two minutes and is gone by six so that a 16-minute battle shows the whole change.

## 10. Not in v1
- **Night** and dusk sight (a time-of-day sight multiplier, flares, night sights): its own design.
- **Wind:** smoke and dust drifting, rain slant, plumes. The clouds stay discs (`combat.md` §6.2).
- **Thermal sights** that see further than eyes in haze and mist (a per-unit weather multiplier), and
  smoke that blocks thermals (`combat.md` §6.11).
- **Ground:** mud after rain (wheeled slower off road), snow depth, dust trails of moving vehicles that
  give them away.
- **Random or campaign weather:** the campaign picks the battle's weather (`campaign-battles.md`; the battle
  file gets the same `weather` block).
- **Sound:** rain masking gunfire, fog carrying sound.
- **Collapse dust** as a sim cloud (a building falling raises a cloud that blocks the street): cosmetic
  under §7.3 until then.
- **AI:** the opponent AI reads spotting only (`opponent-ai.md` §3), so it plays fog as it finds it; it does
  not choose to attack under fog or smoke its own advance more in mist.

## 11. Build order (issues filed by the #913 PR; the lead moved them into M5 Slice: #937, #938, #939 merged, #940 open; then #1066 gave the slice its schedule, §2.3)
1. **L-WX, #937 (`role:lead`, validator):** the cross-file checks of §2: scenario `weather.start` and every `to`
   are `weather.presets` keys and the changes keep `at_s[i] + over_s[i] ≤ at_s[i+1]`; `blast_dust.weapons`
   keys are `he.weapons` ids with `delivery: indirect`, `radius_m` even, `build_s + fade_s ≤ life_s`;
   `no_dust_terrain` entries are `terrain.csv` ids. Merges before any scenario uses `weather`.
2. **S-WX1, #938 (`role:sim`, weather):** load `weather` and the scenario block (§2.1, §2.3, load errors), the
   schedule (§3), the LOS term (§4.1), smoke life (§4.3), read API and `--weather` (§3.3). Tests T-WX-1 to 7.
3. **S-WX2, #939 (`role:sim`, dust):** load `blast_dust`, dust clouds, cap, layers and the observed exception
   (§5), read API source `Dust`. Tests T-DUST-1 to 6. A 600-seed slice soak in the PR, compared with §9.2.
4. **U-WX, #940 (`role:unreal`):** height fog and rain from the weather (§7.1-§7.2), the §7.3 rule applied to the
   #904 effects and dust clouds drawn, the HUD of §6, `-ContentionWeather`, the dust overlay. Test T-WX-U1.
   After S-WX1 (fog) and S-WX2 (dust).

## 12. Tests the sim must pass
Open grid 256 × 128 cells unless stated, `combat_rules.json` as shipped; "soldier" as `combat.md` §6.10
(infantry, 1,000 hp, a rifle with `suppression` 0, range 400 m); positions are cell centres unless stated
(cell (x, y) has centre (2x + 1, 2y + 1) m). The sim lane adds a test-only way to set a schedule on a world.

**Weather (S-WX1)**
- **T-WX-1 (the term):** no schedule: `sightOpacity((10, 50), (110, 50))` is 0 exactly. Schedule
  `{"start": "fog"}`: L = 200 m, opacity = 200 / 300 = 0.6667 (± 1e-4), clear; `dense_fog`: 1.667, blocked;
  `clear`: 0 exactly. `opacity(A, B) = opacity(B, A)`. With a forest band of 20 cells between them
  (`combat.md` T-LOS-1, 0.8) and `haze`: 0.8 + 0.1 = 0.9. A = B: 0. Without a grid, `fog`, same two cells:
  0.6667.
- **T-WX-2 (spotting):** observer O at cell (0, 50), a stationary enemy soldier T at cell (80, 50) (160 m),
  both hold fire. Clear: T spotted by tick 5 (R 240). `fog`: R = 240 × (1 − 160/300) = 112 < 160: never
  spotted in 200 ticks. `fog`, T at cell (50, 50) (100 m): R = 240 × (1 − 100/300) = 160 ≥ 100: spotted by
  tick 5. Isolation (posture): `fog`, T at (80, 50) ordered at tick 100 to move west, toward O: at the first
  spotting tick after it has moved, L ≤ 160 and R = 400 × (1 − L/300) ≥ 186.7 ≥ L: spotted.
- **T-WX-3 (hit chance):** the same shot (`World::fire` at 150 m, open, no cover) in clear and in `fog`:
  the fog hit chance is `0.5 ×` the clear one (± 1e-6 relative). In `dense_fog` no shot is fired at 150 m
  (opacity 150 / 120 = 1.25: not engaged, `combat.md` §2.3).
- **T-WX-4 (schedule):** `{"start": "mist", "changes": [{"at_s": 10, "to": "fog", "over_s": 10},
  {"at_s": 30, "to": "clear", "over_s": 0}]}`. `k` at ticks 0, 199, 200: 0.001; 300: 0.0021667; 399:
  0.0033217 (0.001 + 0.0023333 × 199/200); 400 and 599: 0.0033333; 600: 0. `ms` at 300: 1.375; at 600: 1.0.
  The read API's preset name: `mist` at 199, `fog` at 200 and 599, `clear` at 600; next change at 0: `fog`,
  T 200, D 200; at 400: `clear`, T 600, D 0; at 600: none. (± 1e-6 on k, 1e-6 on ms.)
- **T-WX-5 (smoke life):** a `Smoke` order (`combat.md` T-SMK-5's setup) in `fog`: the cloud has
  `lifeTicks` 1,800, `fadeTicks` 450, `buildTicks` 80; in `heavy_rain` 720, 180, 80; clear 1,200, 300, 80.
  The same order at tick 300 of T-WX-4's schedule (`ms` 1.375): 1,650 and 413 (`round(15 × 1.375 × 20)` =
  round(412.5) = 413). A cloud made in `fog` keeps its ticks after the schedule turns `clear`.
- **T-WX-6 (load errors):** each one alone: `start` not a preset; a `to` not a preset; changes with
  `at_s[0] + over_s[0] > at_s[1]` (10 + 30 > 30); `over_s` −1; 17 changes; a preset with `sight_m` 49 or
  `smoke_life_mult` 0.2; an unknown key in a preset, in the scenario block or in a change. `--weather fogg`:
  exit 2.
- **T-WX-7 (hashes):** a world without a schedule has the same state hash as before S-WX1 for the same
  data hash (reference runs: only the data hash moves, §8.3). Two runs of a replay with a schedule: same
  hash, Linux and Windows (the CI compare). A schedule `{"start": "clear"}` changes the hash (the config is
  present) but no behaviour: the same events as no schedule.

**Dust (S-WX2)**
- **T-DUST-1 (one burst):** an 81 mm round landing at cell (100, 64) on open ground, clear, at tick t: a
  dust cloud, source `Dust`, weapon `mortar_81`, centre (100, 64), `startTick` t + 1, `rc` 3, build 20, life
  240, fade 160. `dustDensity(100, 64)` at ages 0, 80, 200: 0.4, 0.4, 0.1. Cells covered at ages 5, 6, 12,
  13, 18, 19: 1, 5, 5, 13, 13, 29. Opacity on row 64 from (10, 64) to (190, 64) at ages 5, 12, 18, 19, 125,
  126: 0.2, 0.6, 1.0, 1.4, 1.00625, 0.9975 (± 1e-4; §5.4). Removed at age 240.
- **T-DUST-2 (no dust):** the same round on a water cell and on a marsh cell: no cloud. A `Smoke` shell:
  its smoke cloud only. A `cannon_120` HE shot (`fireHe`) and an `agl_40` burst: no cloud. An 81 mm round on
  a building cell: a cloud.
- **T-DUST-3 (caps):** 49 dust clouds: 48 remain, the lowest-id dust cloud gone, ids keep counting. Waiting
  clouds count: 48 dust clouds added on one tick (all waiting until the next) plus one more on the same tick
  leaves 48 and removes the first of them. 128
  smoke clouds plus 48 dust clouds: all 176 alive; one more smoke cloud removes the lowest-id **smoke** cloud
  and no dust cloud; one more dust cloud removes the lowest-id dust cloud and no smoke cloud.
- **T-DUST-4 (layers):** a full grenade cloud (d 1) and a dust cloud (d 0.4) both covering cell c:
  `seen(c)` = 1. A dust cloud alone: `smokeDensity(c)` 0, `dustDensity(c)` 0.4.
- **T-DUST-5 (the observer sees the fall of shot):** `indirect-fire.md` T-HE-4's observed setup with a
  dust cloud (`mortar_81`, full size) at cell(P) from tick 0: P is observed (the observer's ray reads
  `smoke(c)` only) and the timeline equals T-HE-4's. Isolation: a grenade **smoke** cloud there instead:
  not observed (T-SMK-8). A spotting check along the same ray with the dust cloud: opacity includes the
  dust (`seen`).
- **T-DUST-6 (weather):** the T-DUST-1 round in `heavy_rain`: life 60, fade 40 (`12 × 0.25 × 20`,
  `8 × 0.25 × 20`), build 20.

**Unreal (U-WX)**
- **T-WX-U1 (fog matches):** look-dev map, `-ContentionWeather=fog`, a camera 2 m above flat ground, a
  mid-grey card 2 m tall at 150 m and one at 300 m: the measured contrast of each card against the fog is
  at least `exp(−k L)` − 0.05 (0.56 at 150 m and 0.32 at 300 m: the drawn fog is no thicker than the cap), and
  for `clear` the 300 m card's contrast is within 0.05 of an unfogged render. At the `rts150` shot, the
  focus point's transmittance is ≥ 0.6 for every preset (§7.1).
