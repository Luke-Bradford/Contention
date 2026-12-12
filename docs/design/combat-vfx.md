# Combat effects: tracers, muzzle flashes, impacts, blasts, smoke (v1: #245 designed; v1.1: #355 distance readability)

What the player sees when men and vehicles fight. Built by the Unreal lane in visual pass 3 (#223), with
Niagara. Numbers live in `data/vfx.json` (schema `data/schema/vfx.schema.json`), so they can be tuned
without code. Research: `docs/research/23-combat-vfx.md` (and spike 04 for the engine side).

**Golden rule 3 holds everywhere on this page:** every effect is spawned from a sim event
(`World::events()`) or a sim read (`smokeClouds()`, `roundsInFlight()`), never the reverse. Nothing here
changes a result, a hash or the RNG stream. The sim never reads `vfx.json`, so it is not in
`DataTables::contentHash()` and no reference hash changes.

The debug lines and spheres drawn today (`AContentionBattleView::DrawEvents`) stay behind
`Contention.Overlay` (#127); the default view draws this page instead.

## 1. Terms
| Term | Meaning |
| --- | --- |
| step | one sim tick (1/20 s). `World::events()` lists what happened in the last step |
| shooter S, target T | the soldiers named by a `Shot` event; positions are the sim positions at that step |
| muzzle | S's drawn position + 1.45 m up (soldier) or + 2.1 m (vehicle), as drawn today |
| aim point | T's drawn position + 1.1 m up (soldier) or + 1.2 m (vehicle); for a vehicle, the point on its drawn box nearest S at that height |
| class | a weapon's visual class: `vfx.json` → `weapons[weapon id]` → a key of `weapon_classes` |
| d | 2D distance S to the round's end point, metres |
| camera height h | the camera's height above the ground under the screen centre (the `ContentionCameraPawn` ground trace) |
| focus | the ground point under the screen centre |
| shown | a soldier the local player may see: own, or spotted by the local side (`hud.md` §8.1); with fog off, everyone |
| cosmetic RNG | an `FRandomStream` seeded per event with `HashCombine(step, event index)`. **Never `simcore::Rng`.** The same replay looks the same every time |

## 2. Reading a step's events
Every `Shot` gets exactly one **outcome**, found by scanning the whole step's list (order inside the list
differs by delivery; see the note below):

| Outcome | How to find it | Where the round ends |
| --- | --- | --- |
| **cover** | a `CoverHit` with the same shooter and target (the first unmatched one after the `Shot`, as `ContentionImpacts::StoppedShots` does today) | on the cover face (`ContentionImpacts::CoverImpactPoint`, built in #204), 1.0 m above ground |
| **direct HE** | an `Impact` with `indirect = false` and the same shooter and weapon | at the impact point I (`Impact.at`), on the ground |
| **hit** | a `Hit` with the same shooter, target and weapon that is **not** a blast victim (below) | the aim point |
| **miss** | none of the above | the miss point M (§2.2) |

**Blast victims:** a `Hit` is a blast victim when the same step has an `Impact` with the same shooter
and weapon. It is not the end of a `Shot`; it marks a man caught by the blast (§5.4). This works because a
shooter fires at most one shot per step (cooldowns are at least one tick) and tubes fire only indirectly.

**List order differs:** a direct HE shot emits `Shot`, `Impact`, then the blast's `Hit`s; an indirect round
emits its blast `Hit`s **before** its `Impact` (`World::landRound`). So pair by scanning the whole step,
never by "the next event".

Other events used here: `RoundLaunched` (§3.6), `Impact` with `indirect = true` (§5), `Kill` (§4.5),
`SmokeLaunched` (§6). Planned events take over from the stop-gaps below when they land: `Bounce` and
`Penetration` from vehicle damage (#149, `vehicles.md` §8.7), and `Impact.shell = Smoke` from mortar smoke
(#196, `combat.md` §6.5).

### 2.1 Arrival time
The sim resolves a shot in the step it fires; the drawn round takes a moment to get there:
```
t_f = min(d / speed_mps, max_flight_s)        # class numbers; drawn speed = d / t_f
```
Everything at the round's end (impact puff, hit reaction, cover chips, blast, a death, §4.5) starts
`t_f` seconds after the step's presentation time. HUD numbers (cards, pips, tickets) follow the sim at
once and are not delayed: a squad card may lose a pip up to `max_flight_s` (at most 2 s) before the man
falls. Accepted: the card is the truth; the world catches up.

### 2.2 The miss point M
From the cosmetic RNG, for a miss of a shot S → T:
```
u = (T − S) / |T − S|,  v = (−u.y, u.x)                 # 2D, sim positions
over = uniform(2, 10 + 4 × impact_scale)                 # metres past the target
side = uniform(−1, 1) × (0.5 + 2.5 × min(d_T / range_m, 1))   # d_T = |T − S|, range_m from weapons.csv
M    = T + over·u + side·v                               # on the ground (ground height at M)
```
- If M is outside the map, the tracer is drawn to M and no impact is drawn.
- The surface at M is the feature of cell(M) if it has one, else its terrain class (§4.1).
- A round that would have to pass through a building to reach M is not checked: misses are cosmetic and
  short (at most 34 m past the target for a tank gun).

Worked example: a `gpmg_762` (class `mg`, impact_scale 1.2, range 900 m) misses a man 450 m away. `over`
lies in [2, 14.8] m; `side` in ±(0.5 + 2.5 × 0.5) = ±1.75 m. The puff lands up to 14.8 m beyond him and
1.75 m to either side, so a burst reads as "fire around him", not "fire at nothing".

## 3. Rounds in the air
### 3.1 Per class (`vfx.json` → `weapon_classes`)
| Class | Weapons | Tracer every | Rounds per Shot | Tracer length × width | Speed m/s | Max flight s |
| --- | --- | --- | --- | --- | --- | --- |
| rifle | rifles, `dmr_762` | none | 1 | – | 900 | 0.5 |
| mg | `lmg_556`, `gpmg_762` | 2nd Shot | 3 | 6 m × 4 cm | 850 | 0.6 |
| hmg | `hmg_127` | 2nd Shot | 3 | 9 m × 7 cm | 850 | 1.0 |
| autocannon | `autocannon_*` | every Shot | 2 | 12 m × 12 cm | 1,100 | 1.0 |
| tank_gun | `cannon_105/120/125` | every Shot | 1 | 15 m × 20 cm | 1,650 | 1.0 |
| agl | `agl_40` | none (the grenade is not drawn) | 1 | – | 240 | 1.5 |
| rocket | `at_rocket` | every Shot, with smoke trail | 1 | 3 m × 15 cm | 150 | 2.0 |
| missile | ATGMs, `loiter_munition`, SAMs | every Shot, with smoke trail | 1 | 2 m × 15 cm | 250 | 2.0 |
| mortar, howitzer, mlrs | indirect `he` weapons | none (they use `RoundLaunched` / `Impact`) | 1 | – | – | – |
| none | `breach_charge` | none: the class draws **nothing at all** (no tracer, flash, impact puff or hit look; a `none` Shot is skipped after pairing). Not built in the sim | | | | |

### 3.2 Which Shots draw a tracer
Each soldier keeps a **shot counter** n (presentation memory, 0 at the start of the battle, +1 for each
of its `Shot` events). A Shot draws a tracer when `tracer_every > 0` and `n mod tracer_every = 0`
(counted before the +1), so a gunner's first Shot is a tracer.

**Realism vs readability:** real belts carry one tracer in five rounds (4 ball : 1 tracer). Our MG fires
180–200 Shots a minute (`weapons.csv` practical rate) where a real one fires 600–900 rounds a minute in
bursts, so one Shot stands for about three rounds (`visual_rounds` 3). A tracer every 2nd Shot is then
one in six rounds drawn, close to the real 1:5, and an MG shows a tracer every 0.6 s, which is what makes
"that's the gun" readable. Rifles carry ball ammunition: no tracer (§7.3 says how their fire still reads).

### 3.3 Drawing a tracer
- A bright streak `length_m` long (or the whole path if shorter), `width_cm` wide, in the **shooter's
  faction tracer colour** (`tracer_colours`, §7.2), HDR emissive with bloom, no light.
- Its head moves from the muzzle to the round's end point at the drawn speed (§2.1) and disappears there.
  A miss continues to M; a cover outcome stops on the cover; direct HE stops at I.
- **Ricochet** (only on an `armour_bounce`, §4.2, with chance `hits.armour_bounce.ricochet` from the
  cosmetic RNG): a second, dimmer tracer (50 % brightness) from the hit point, 20–60 m long, deflected
  20–60° from the shot line and 5–30° up, lasting 0.3 s.
- **Trail** (`trail: true`): a thin grey smoke ribbon left along the path, fading over 2 s.
- On screen the streak's core is never narrower than `tracer_min_width_px` (3 px) or shorter than
  `tracer_min_length_px` (8 px): at the far camera a 6 m tracer is 7 px long and would vanish otherwise.
- Away from the close camera the streak is enlarged, haloed and leaves an afterglow (§7.5).

### 3.4 The unseen shooter (`hud.md` §8.3, refined)
A Shot whose shooter is not **shown** draws no muzzle flash. Its round is drawn only over the last
`TracerClipMetres` (40 m, the built HUD setting) before its end point:
- a tracer Shot draws its tracer over that stretch;
- any other Shot draws the **unseen streak** over it (`readability.unseen_streak`: white, 35 % alpha,
  2 cm wide, 0.08 s), so a rifle firing from a hidden position still shows which way the fire comes from.
  It keeps its own floor `unseen_streak.min_width_px` (1.5 px), is **not** enlarged by the read scale and
  has no halo or afterglow (§7.5): it is a faint hint, never as bold as a real tracer.

The impact at the end point is drawn as usual. **Fun first**: the bearing without the range, as `hud.md`
§8.3 already argues.

### 3.5 Muzzle effects (`weapon_classes.*.muzzle`)
On a Shot from a shown shooter, at the muzzle, pointing along the shot line:

| Class | Flash size | Flash time × rounds | Smoke puff | Light | Drawn when far |
| --- | --- | --- | --- | --- | --- |
| rifle | 0.35 m | 0.05 s × 1 | 0.4 m | no | no |
| mg | 0.5 m | 0.04 s × 3 (0.07 s apart) | 0.6 m | yes | yes |
| hmg | 0.9 m | 0.05 s × 3 | 1.0 m | yes | yes |
| autocannon | 1.2 m | 0.05 s × 2 | 1.5 m | yes | yes |
| tank_gun | 4.0 m | 0.08 s × 1 | 8 m dust ring on the ground around the vehicle | yes | yes |
| agl | 0.6 m | 0.05 s × 1 | 0.8 m | no | no |
| rocket | 1.5 m | 0.08 s × 1 | `smoke_m` 3 m, drawn as a backblast cloud behind the firer | yes | yes |
| missile | 1.5 m | 0.1 s × 1 | `smoke_m` 4 m, drawn as a launch cloud around the firer | yes | yes |

- The flash is a star-shaped emissive sprite of `flash_m` across, random roll per flash. With
  `visual_rounds` > 1 the flashes repeat 0.07 s apart (a burst).
- The smoke puff is a **haze** (grey-white, `muzzle_haze.alpha` 20 %) that grows from 0.3 × to
  `muzzle_haze.grow_x` × `smoke_m` (1.8 ×) and lives `muzzle_haze.life_s` (5 s, ± 20 % per puff), so a
  position that keeps firing sits in a thin haze (§7.5). Exceptions: the tank gun's puff is a low dust ring
  around the vehicle (the blast lifts the ground), fading over 3 s; rocket and missile clouds are 5 puffs at
  55 % alpha, full `smoke_m`, fading over 1.5 s.
- One dim glow (0.8 × `flash_m` shrinking to 0.5 ×, 30 % of the flash's brightness) covers the whole
  burst and holds `muzzle_afterglow_s` (0.12 s) past its last flash: a 0.05 s flash is 3 frames, the
  afterglow lets a still or a glance catch the firing position.
- **Light:** a point light, warm (`#FFB060`), radius `4 × flash_m`, flickering for the flash time, only
  when h < `camera.far_min_m` (400 m) and only for the `budget.muzzle_lights` (16) flashes nearest the
  focus; the rest are emissive only.
- Never smaller on screen than `flash_min_px` (3 px) when drawn.

### 3.6 Indirect fire launch
On `RoundLaunched` from a shown tube (`indirect-fire.md` §9): the class muzzle at the tube, pointing up
(mortar 1.0 m flash, 2 m smoke; howitzer 5 m flash, 8 m smoke; mlrs a 0.3 s rocket flare and 6 m smoke).
The shell itself is not drawn in flight; the incoming whistle and ring of `indirect-fire.md` §9 are the
warning.

## 4. Impacts
### 4.1 By surface (`vfx.json` → `surfaces`)
For a **miss** (at M) or a **cover** outcome (on the face), the surface is the feature of that cell if any,
else the terrain class. The puff's size is `puff_m × impact_scale` of the shooter's class; it lives `life_s`;
with chance `sparks` (cosmetic RNG) a few sparks fly too.

| Surface | Look | Colour | Puff | Life | Sparks |
| --- | --- | --- | --- | --- | --- |
| open, field | soil kicked up | brown `#8A7458` / `#7A6A48` | 0.5 m | 1.2 / 1.0 s | – |
| road | grey asphalt dust | `#8C8C88` | 0.4 m | 0.8 s | 20 % |
| track | pale dust cloud | `#A08F6E` | 0.6 m | 1.5 s | – |
| forest, hedge | leaves, twigs, dust | `#5E5A3A` / `#4F6B35` | 0.4 m | 1.5 / 1.0 s | – |
| urban | concrete dust | `#A7A39A` | 0.5 m | 1.4 s | 10 % |
| marsh | mud splash | `#4E4A36` | 0.4 m | 0.8 s | – |
| water | small white spout (height 3 × puff) | `#C8D4D8` | 0.3 m | 0.9 s | – |
| wall | stone chips + grey dust | `#9E978A` | 0.5 m | 1.6 s | 30 % |
| building | plaster dust + chips | `#B9B2A4` | 0.6 m | 1.8 s | 10 % |
| hulk | sparks only | `#FFC060` | 0.3 m | 0.4 s | always |

Examples: an `hmg_127` miss on a field is a 1.0 m brown puff (0.5 × 2.0); a tank round stopped by a wall
is a 3 m burst of stone and dust (0.5 × 6.0).

**Dust colour** (#341, #355): the drawn puff is the table colour lifted toward pale dry dust,
`lerp(colour, pale_dust.colour, pale_dust.mix)` = halfway to `#C4BCAD`, mixed in linear colour (both hex
values are sRGB). Dark soil on dark grass vanished at 100 m; real impact dust is fine and reads lighter than
the ground it came from. Water spouts and hulk sparks keep their table colour. Each puff also leaves
**lingering dust** (§7.5).

### 4.2 Hits on soldiers and vehicles (`vfx.json` → `hits`)
- **Soft target** (a soldier whose unit has `armour_front` 0 in `units.csv`, and every generic soldier): a small dust-and-cloth puff
  (0.3 m, 0.5 s) at the aim point, and the hit reaction of the man. **No blood or gore** (taste call: the
  game shows war from the drone's view, not up close; the PO can change it).
- **Armoured target** (`armour_front` > 0):
  - **Until #149** (no `Bounce`/`Penetration` yet): compare as the sim does, `pen = max(ke_pen, he_pen)` of
    the weapon against the target unit's front armour. `pen < armour` → **bounce**, else **penetration**.
  - **After #149:** `Bounce` → bounce, `Penetration` → penetration; ignore the comparison.
  - **Bounce**: sparks (`#FFD080`, 0.4 × impact_scale m, 0.3 s) at the aim point, and a ricochet (§3.3).
  - **Penetration**: a hot white flash (1.0 × impact_scale m, 0.25 s) and a wisp of dark smoke out of the
    hull for `smoke_s` (3 s). What the vehicle then shows (burning, brew-up, crew bailing) is #151's.

### 4.3 Cover hits (`CoverHit`)
The cover's surface puff (§4.1) on the face, plus a 0.15 s spark flash on wall and hulk cells. The man
behind gets no hit reaction (he was not hit). This replaces the placeholder of #204.

### 4.4 Distance and caps
At the far camera (h ≥ `far_min_m`, 400 m) puffs with `puff_m × impact_scale` under 1 m are not spawned
(soldier-level detail, under a pixel there). Every spawn counts against `impacts_per_s` and
`impacts_live` (§7.4).

### 4.5 Deaths
A `Kill` of a soldier who had a hit outcome (or blast victim `Hit`) this step plays his death at that
hit's arrival time; any other `Kill` plays at once. A man killed while not shown leaves no body
(`hud.md` §8.1).

## 5. HE blasts
On an `Impact` (direct HE at the shot's arrival time, §2.1; indirect at once, the sim already flew the
shell): one blast at I, whatever the side, fog or not (explosions are seen and heard across the field and
give away nothing the sim hides: the firer is not shown). Numbers per `he` weapon from
`vfx.json` → `blasts`:

| Weapon | Flash | Dirt column (height, life) | Dust ring | Scorch decal (radius, life) | Shake (A0, radius, time) |
| --- | --- | --- | --- | --- | --- |
| `agl_40` | 1.5 m | 3 m, 1.5 s | 4 m | 0.8 m, 30 s | 0.05, 60 m, 0.4 s |
| `breach_charge` (`combat_rules.json` → `breach.weapon`; `engineers.md` §2.3, sim #448) | 2.5 m | 6 m, 2.5 s | 8 m | 2 m, 300 s | 0.2, 150 m, 0.5 s |
| `cannon_105/120/125` (HE) | 3 m | 8 m, 3 s | 10 m | 1.5 m, 90 s | 0.25, 200 m, 0.6 s |
| `mortar_81` | 3 m | 8 m, 3 s | 12 m | 1.2 m, 120 s | 0.25, 200 m, 0.6 s |
| `mortar_120`, `mortar_120_guided` | 4 m | 12 m, 4 s | 18 m | 1.8 m, 180 s | 0.4, 300 m, 0.8 s |
| `rocket_122` | 5 m | 15 m, 4 s | 20 m | 2.0 m, 240 s | 0.55, 400 m, 0.9 s |
| `howitzer_152/155` | 6 m | 20 m, 5 s | 26 m | 2.5 m, 300 s | 0.7, 500 m, 1.0 s |

### 5.1 The pieces
1. **Flash:** a white-orange fireball sphere of `flash_m` across, 0.1 s, with a light (radius
   `8 × flash_m`, 0.15 s); blast lights do **not** count against `muzzle_lights` and are always allowed.
2. **Dirt column:** soil and smoke thrown up to `column_m`, rising in the first 0.4 s, then hanging and
   thinning over `column_s`; some clods fall back. Coloured from the surface at cell(I) **lifted toward
   pale dust**: `lerp(surfaces[...].colour, pale_dust.colour, pale_dust.mix) × pale_dust.column_shade`
   (halfway to `#C4BCAD`, then 10 % darker). Ratified in #355 from the #341 proof: the v1 rule
   ("darkened 30 %") made the column vanish against the grass at 100 m; the lifted column reads, and a
   dry-ground HE plume is grey-brown dust in reality too. Building cell: `building` colour
   × `building_column_shade` (0.8). Water: the `water` colour. The dust ring (3.) takes the lifted
   colour without the shade.
3. **Dust ring:** a low ground-hugging ring of dust spreading to `ring_m` over 1 s, fading by `column_s`.
   It is deliberately smaller than the sim's `outer_m` (fragments fly further than dust).
4. **Scorch decal:** a dark crater mark of `decal_m` radius, fading out over the last 20 % of `decal_s`.
   The oldest decal goes first past `decals_live` (200).
5. **Camera shake** (§5.2).

**By surface at cell(I):** water: a white spout to `column_m`, no decal, no dust ring. Building cell: grey
plaster dust and debris instead of soil, no decal. Road: as soil but grey dust, decal kept. Marsh: mud
column at 0.7 × `column_m`, decal kept.

### 5.2 Camera shake
For each blast, with D = distance from I to the focus:
```
A = shake × max(0, 1 − D / shake_radius_m)² × H(h)
H(h) = 1 for h ≤ F, 0 for h ≥ N, (N − h) / (N − F) between   # F = camera.shake_full_below_m (100), N = camera.shake_none_above_m (600)
```
The shake decays linearly from A to 0 over `shake_s`. Several at once: the camera uses the **largest**
current amplitude, never the sum. A = 1 means ±0.5° pitch and yaw at 12 Hz plus ±0.3 m vertical.

Worked example: a `mortar_120` lands 150 m from the focus, camera at the tactical start height 90 m:
`0.4 × (1 − 150/300)² × 1 = 0.4 × 0.25 = 0.1`, a light 0.8 s tremor. The same round seen from 350 m up:
H = (600 − 350) / (600 − 100) = 0.5, A = 0.05. A `howitzer_155` 50 m from the focus at 90 m: `0.7 × (0.9)² = 0.567`. At the
operational height (1,500 m) nothing shakes.

### 5.3 Blast victims
A blast victim `Hit` (§2) on a shown soldier plays his hit reaction at the blast time (no extra puff: the
dust ring covers it). On a vehicle (`vehicle_hit_m`, roof): the bounce or penetration look of §4.2 at its
roof.

## 6. Smoke
The match with the sim is already fixed by `combat.md` §6.8 (one volume per active cloud, footprint radius
`2·r + 1` m, opacity proportional to d, radius eased over at most 0.5 s, never dense smoke outside the
footprint, never a covered cell visibly clear, drawn for every player). This section is the look.

| Source (`vfx.json` → `smoke`) | Colour | Top | Launch |
| --- | --- | --- | --- |
| `grenade` | off-white `#D8D8D2` | 6 m | `combat.md` §6.8 arc; a canister hiss of thin smoke at P during the wait |
| `discharger` | light grey `#C9C9C4` | 7 m | a pop and a short grey streak from the vehicle to each disc (`burst: pop`) |
| `mortar_81` shell | bright white `#F2F2EE` | 12 m | burst of burning white streamers arcing out ~10 m for 1 s (`burst: streamers`) |
| `mortar_120` shell | bright white `#F2F2EE` | 15 m | as above, ~12 m |

- **Volume:** soft billowing puffs (six-way-lit flipbooks, research spike 04 §4.1), at most
  `smoke_sprites_per_cloud` (24) per cloud: fewer, larger puffs as the cloud grows. The core alpha is
  `max_alpha × d` (0.95 at full density: you cannot see through it, as the sim says). Alpha falls to 0
  only in the outer 1 m of the footprint, so the edge looks soft but every covered cell looks covered.
- **Height:** a dome rising to `top` at full radius, the top thinning (wisps may go 20 % above `top`).
- **Build:** grows with r (`combat.md` §6.2) in whole-cell steps eased over 0.5 s; **fade:** alpha follows
  d down to 0 at expiry. No drift (no wind in the sim, `combat.md` §6.2 "fun first").
- Mortar smoke streamers need `Impact.shell` (#196); until then only grenades and dischargers exist.
- **No GPU volumetric path** (heterogeneous volumes, Niagara Fluids): the 2080 Ti driver fault in STATUS
  (Blender note). Sprites only.

## 7. Readability on the RTS camera
### 7.1 What stays visible at every height
Camera bands from `hud.md` §3 (`vfx.json` → `camera`): close h ≤ 40 m, tactical in between, **far**
h ≥ 400 m (the operational band, 1.13 px per metre).

| Effect | Close / tactical | Far |
| --- | --- | --- |
| Tracers, rocket and missile trails | yes | **yes**, minimum 3 × 8 px |
| Unseen streak | yes | yes, at least `unseen_streak.min_width_px` (1.5 px) wide |
| Muzzle flash with `far: true` (MGs and up) | yes | **yes**, minimum 3 px |
| Rifle and AGL muzzle flash | yes | no |
| Impact, cover-hit and bounce puffs under 1 m (`puff_m × impact_scale`, §4.4) | yes | no |
| The same, 1 m and over (HMG and heavier) | yes | yes |
| Soft hits, ricochets | yes | no |
| Penetrations | yes | **yes** |
| HE blasts | yes | **yes**: flash ≥ 6 px, column ≥ 12 px tall |
| Scorch decals | yes | yes (free once placed) |
| Smoke clouds | yes | **yes** (they block sight: they must read) |
| Muzzle lights | close and tactical below 400 m only | no |

The rule behind it: at the far camera the player reads **where the fighting is, which way it goes, and
where shells land**. Tracers carry direction, blasts and smoke carry area. Per-man detail goes.

### 7.2 Colour and colour-blind safety
- **Faction is never told by effect colour alone.** The HUD carries it: own rectangle vs enemy diamond
  icons, frame colours, and the direction of fire from known positions (`hud.md` §4, §7.1). So tracer
  colours may follow realism.
- **Tracer colours** (`tracer_colours`): red-orange `#FF4A2A` for ADC, SCU, IOF (strontium, NATO practice);
  green `#7CFF5A` for EDP, PSA, DSA (barium, Soviet and Chinese practice). For deuteranopes these two look
  alike; that is acceptable because of the rule above, and they stay **bright against terrain** (both read
  as light streaks on the dark brown-green ground).
- Effects never use the HUD's signal colours as their main colour: selection green, pace yellow/cyan, the
  fall-back orange-red, the engage red (`hud.md` §7.2–§7.3). Smoke stays neutral white-grey; dust takes the
  ground colour.

### 7.3 How fire reads without rifle tracers
A rifle squad's fire reads through its muzzle flashes (close and tactical), the puffs landing around its
target, and the HUD's under-fire brackets on the squad being shot at (`hud.md` §7.1). An MG in the squad
adds tracers. From hidden shooters the unseen streak (§3.4) shows the bearing.

### 7.4 Performance caps (`vfx.json` → `budget`)
Target: **60 fps or better on the home server's 2080 Ti** with **VFX at most `vfx_gpu_ms` (4 ms) of GPU**,
measured with `stat GPU` / `ProfileGPU`. Architecture from spike 04 §3: one Niagara system per effect type
fed by Niagara Data Channels or an instanced tracer manager; **never one actor or component per round**.

| Cap | Value | When full |
| --- | --- | --- |
| live tracers | 600 | new tracer replaces the oldest |
| live muzzle flashes | 400 | drop (ladder below) |
| muzzle lights | 16 | the rest emissive only |
| impact spawns per second | 400 | drop (ladder below) |
| live impacts | 300 | drop (ladder below) |
| live decals | 200 | oldest decal goes |
| live blasts | 40 | the oldest blast's column ends early; the new blast always spawns |
| smoke sprites per cloud | 24 | – (128 clouds max, the sim's `max_clouds`) |
| camera shakes | 1 (the largest, §5.2) | – |

**Drop ladder** (first dropped first; within a rung, off-screen before on-screen, then farthest from the
focus first): 1. miss puffs; 2. rifle and AGL muzzle flashes; 3. soft hit and cover hit puffs;
4. other muzzle flashes; 5. tracers. **Never dropped:** HE blasts, penetrations, smoke clouds, the unseen
streak (it is the only sign of hidden fire). A dropped effect changes nothing in the sim.

Sizing: the caps, not the shot count, bound the cost. In the worst case every one of the 2,000 soldiers of
the 250-squad armed reference battle (`simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data`)
fires about once a second; the ladder then drops miss puffs and rifle flashes first, which at that density
read as one haze anyway (spike 04 §3.3: "a puff per burst reads the same as one per round"). The cap values
are starting points: measuring that battle in Unreal and tuning them is the stress spike's job (#15); #223
is done at 60 fps on the map 01 battle.

### 7.5 Reading at RTS distance (`vfx.json` → `readability`, #341, #355)
At 100–150 m from the camera (the usual RTS height) soldier-scale effects at true size are a few pixels
and gone in 2–3 frames. So, away from the close band, they are drawn **larger** and **linger**.

**Read scale.** For an effect at distance D (m) from the camera:
`S = clamp(D / camera.close_max_m, 1, distance.max_scale)` = `clamp(D / 40, 1, 5)`.
Drawn size = `size × lerp(1, S, w)`, w the effect's weight. Then the px floors (§3.3, §3.5, §7.1) apply
on top: `max(scaled size, floor)`. Sim sizes, ranges and hit points never change; only the sprite grows.

| Weight (`distance.weight`) | Effects |
| --- | --- |
| `primary` 1.0 | muzzle flashes and their afterglow, muzzle haze, impact puffs and lingering dust, water spouts, cover chips, tracers (length and width), blast debris clods |
| `secondary` 0.5 | sparks, the penetration flash and its hull smoke, rocket and missile launch clouds, missile/rocket smoke trails |
| `blast` 0.3 | HE blast column and dust ring, the tank gun's muzzle dust ring (sized by §5 already, so they take a little) |
| 0 (none) | the HE blast flash (its 6 px floor is enough), smoke clouds (they are the sim's cloud, §6), the unseen streak (§3.4), scorch decals |

Worked example (`close_max_m` 40): D = 25 m → S = 1 (real size). D = 141 m (the ref100 camera to its
focus) → S = 3.525; a 0.5 m mg muzzle flash is drawn 1.76 m; a 3 m agl_40 column (w 0.3) is drawn
`3 × (1 + 0.3 × 2.525)` = 5.27 m. D = 600 m → S = 5; the mg flash is 2.5 m.

**Tracers.** Core width `max(width_cm × S, tracer_min_width_px)` and length `max(length_m × S,
tracer_min_length_px)`. Under the core a soft **halo** `tracer_halo.width_x` (3) × the core's width at
`tracer_halo.glow` (35 %) brightness; the core itself is whitened so it reads hot (shading, renderer's
choice). Behind the streak an **afterglow** `tracer_afterglow.length_x` (3) × the streak's length (never
past the muzzle), `width_x` (1.5) × the core's width, `glow` (35 %) brightness. On arrival the tail
**drains** into the end point over `drain_s` (0.15 s), the halo and afterglow fading with it.

**Lingering impact dust.** Every impact puff of §4.1 (not water, not hulk) adds one thin dust sprite at the
point, born 0.1 s after the puff, living `impact_linger.life_x` (3) × `life_s`, at `alpha` (40 %), growing
from 0.8 × to `grow_x` (2.2) × the puff size: a burst's fall of shot stays readable for a few seconds.
Example: an mg miss on a field (puff 0.6 m, life 1.0 s) leaves dust for 3 s growing to 1.32 m (× S).

**Muzzle haze and afterglow**: §3.5 (`muzzle_haze`, `muzzle_afterglow_s`).

**Not in data** (renderer shading, tuned by eye with the proof shots): glow multipliers, alpha thickening
of puffs and columns, the core's white, particle counts and velocities. They change how an effect is
shaded, not how big it is or how long it lasts.

Proof (#341, `D:\Contention\work\341\proof\`, not in git): the ref100 and rts150 pairs (`*_off`/`*_on`) and the
blast burst sheet.

## 8. Realism vs readability: where we exaggerate on purpose
| Exaggeration | Real | Ours | Why |
| --- | --- | --- | --- |
| Tracer size | a few cm, visible as a dot-streak | 6–15 m streak, ≥ 3 × 8 px | must read from 90–1,500 m up |
| Tracer rate per MG Shot | 1 in 5 rounds | 1 in 2 Shots (≈ 1 in 6 rounds, §3.2) | sim Shot = ~3 rounds |
| Flight time | ATGM 8–20 s to 2.5 km; 40 mm grenade 1–7 s | capped at 2 s / 1.5 s | the sim resolves the hit at once; a 10 s missile after the tank already died reads as a bug |
| Unseen-shooter streak | you hear the crack, see nothing | a faint 40 m streak | "why is my squad pinned?" must be answerable (`hud.md` §8.3) |
| Blast flash and column | short, often hidden by dust | bright flash, column ≥ 12 px | shells landing are the most important thing to see |
| Camera shake | – | light, max-not-sum, none when high | feel near the action; never hurts aiming at strategic height |
| Effect size with distance (§7.5) | true size at any range | up to 5 × (blasts 2.2 ×) beyond 40 m | a 0.5 m flash at 140 m is under 2 px for 3 frames (≈ 452 / D px per metre, §7.1's 1.13 at 400 m); the fight must read at RTS height |
| Tracer halo and afterglow | the eye smears a tracer a little | a 3 × halo and a 3 × dim tail, 0.15 s drain | direction of fire reads in a still, not only in motion |
| Muzzle afterglow, haze, lingering dust | flash gone in a frame; light smoke drifts off | 0.12 s glow, 5 s haze, impact dust 3 × its life | where a squad is and where its rounds fall stay visible for seconds |
| Dust colour | dry dust is pale; wet soil dark | all ground dust lifted halfway to pale `#C4BCAD` | dark puffs vanished on map 01's grass; pale reads and is realistic for dry ground |
| Smoke | drifts and thins downwind | stays a disc, sharp-ish edge | matches the sim exactly (`combat.md` §6.2) |
| Gore | – | none | taste (§4.2) |

Kept **real**: no rifle tracers, red vs green tracers by heritage, 1:5-like MG rate, tank muzzle dust ring,
water spouts instead of craters, white phosphorus-like streamers on mortar smoke, no shell drawn in flight.

## 9. Worked example: a squad fight, one step
Step 4,210. An ADC `gpmg_762` gunner S (shown, shot counter n = 6) fires at an EDP rifleman T 300 m away;
in the same step an EDP rifleman R, hidden in a wood, fires at an ADC rifleman Q 250 m away, and an ADC
`mortar_81` round lands 20 m from three EDP men, catching one. Events (in list order):
`Shot(S→T, gpmg)`, `Shot(R→Q, rifle)`, `Hit(R→Q, rifle)`, `Hit(tube→U, mortar_81)`, `Impact(tube,
mortar_81, I, indirect)`, then, in the apply step of the **same** step (same `events()` list, `combat.md` §5 step 6), `Kill(R→Q)`, `Kill(tube→U)`.
- `Shot(S→T)`: no CoverHit, no direct Impact, no Hit for (S, T) → **miss**. n = 6, 6 mod 2 = 0 → **tracer**,
  red-orange, 6 m × 4 cm. d to M ≈ 300 + over. t_f = min(≈ 306 / 850, 0.6) ≈ 0.36 s. Muzzle: 3 flashes
  0.07 s apart, light (if within the 16 nearest). After 0.36 s a soil puff at M of 0.6 m (0.5 × 1.2).
- `Shot(R→Q)`: R not shown → no flash; `Hit(R→Q)` has no matching Impact → **hit**. Rifle: no tracer, so
  the **unseen streak** over the last 40 m to Q. t_f = min(250 / 900, 0.5) = 0.28 s: Q's cloth-dust puff
  and, from `Kill(R→Q)`, his death at 0.28 s. His card loses the pip now.
- `Hit(tube→U)`: an `Impact` with the same shooter and weapon exists → **blast victim**. `Impact` is
  indirect → blast at once at I: 3 m flash, 8 m column, 12 m ring, 1.2 m decal for 120 s; U (spotted)
  plays his hit reaction and, from `Kill`, dies at once. Camera at 90 m, focus 150 m from I:
  A = 0.25 × (1 − 150/200)² × 1 = 0.25 × 0.0625 ≈ 0.016 for 0.6 s (barely a tremor: an 81 mm round
  150 m away should not rock the view).

## 10. Tests (T-VFX; Unreal automation, pure functions)
Put the rules in pure functions (`ContentionVfx::*`), as `ContentionImpacts` and `ContentionFog` do, and test
them with `vfx.json` loaded:
- **T-VFX-1 outcome pairing.** Lists: `[Shot(1→2), CoverHit(1→2)]` → cover; `[Shot(1→2), Hit(1→2)]` → hit;
  `[Shot(1→2)]` → miss; `[Shot(3→4, cannon_120), Impact(3, cannon_120, direct), Hit(3→5), Hit(3→4)]` →
  direct HE, and both Hits blast victims; `[Hit(7→8, mortar_81), Impact(7, mortar_81, indirect)]` → one
  blast victim, no Shot outcome. Two Shots from different shooters at one target with one CoverHit pair
  only the matching shooter.
- **T-VFX-2 tracer choice.** `mg` gunner, shots n = 0…5 → tracer on 0, 2, 4. Rifle → never. Tank gun →
  always. `breach_charge` → never and no muzzle.
- **T-VFX-3 arrival time.** gpmg at 425 m → 0.5 s; hmg at 1,200 m → 1.0 (capped); ATGM at 2,000 m → 2.0;
  AGL at 300 m → 1.25; rifle at 250 m → 0.2778 (± 0.001).
- **T-VFX-4 miss point.** For the §2.2 example (gpmg, impact_scale 1.2, d_T = 450, range 900), over 1,000
  seeds: every M has `over` in [2, 14.8] and |side| ≤ 1.75; the same (step, index) gives the same M twice.
- **T-VFX-5 surface.** M on a wall cell → `wall`; on a field cell with no feature → `field`; off the map →
  no impact.
- **T-VFX-6 armour stop-gap.** `rifle_556` (pen 0) on `adc_mbt` (front 24) → bounce; `autocannon_30`
  (ke_pen 5) on `edp_mbt` (front 20) → bounce; `cannon_120` (ke_pen 26) on `adc_ifv` (front 8) →
  penetration; `cannon_120` on `adc_mbt` (26 ≥ 24) → penetration (the sim's rule is `pen < armour` = no
  damage).
- **T-VFX-7 camera shake.** Each within ± 0.001: the three numbers of §5.2 (0.1, 0.05, 0.567) and the `mortar_81` one of §9 (0.015625); D ≥ radius → 0;
  h = 1,500 → 0; two shakes 0.1 and 0.3 → 0.3.
- **T-VFX-8 drop ladder.** With `impacts_live` full of miss puffs, a new cover hit spawns and a miss puff
  goes; with it full of cover puffs, a new miss puff is dropped; a blast always spawns.
- **T-VFX-9 fog.** Unseen shooter: no flash, streak/tracer only over the last 40 m (reuse
  `ContentionFog::TracerStart`).
- **T-VFX-10 data.** `vfx.json` loads; every weapon in `weapons.csv` maps to a class (else the loader logs
  and uses `none`).
- **T-VFX-11 read scale.** `close_max_m` 40, `max_scale` 5: D = 25 → 1; D = 40 → 1; D = 141 → 3.525
  (± 1e-4); D = 600 → 5; D ≤ 0 or NaN → 1; `close_max_m` 0 → 1; a max below 1 → 1. Drawn size of 50 cm
  at S = 3: weight 0 → 50, 1 → 150, 0.5 → 100, 0.3 → 80 (± 1e-3); weight 2 clamps to 1 → 150.
- **T-VFX-12 dust colour.** Linear RGB, ± 0.002 per channel: `open` `#8A7458` = (0.2542, 0.1746, 0.0976);
  `pale_dust` `#C4BCAD` = (0.5520, 0.5029, 0.4179); the open-ground puff, mix 0.5 = (0.4031, 0.3388,
  0.2577); its blast column, × 0.9 = (0.3628, 0.3049, 0.2320). Hulk and water puffs keep their table colour.

**Acceptance for #223** (by eye, as the issue says): before/after screenshots at close, tactical and far
heights on map 01, and a short capture of the map 01 battle (`-ContentionAdvanceTo=512,520`) with fps ≥ 60
on the 2080 Ti; plus a mortar mission and a smoke grenade on screen.

## 11. Not in M1
Sound (designed in `combat-audio.md`, #321), burning wrecks and brew-ups
(#151), helicopter and air-defence effects, illumination rounds and night, wind-blown smoke, craters that
change the ground, weather. The sim's ATGM and grenade flight time (a sim rule, not a look) is a later
design question.

## 12. Build order
1. **#223 (Unreal)** loads `data/vfx.json`, implements §2–§7 with the tests of §10.
2. **Validator (lead, #255)**: the cross-checks of `vfx.json`, before or with #223.
3. #151 (vehicle damage view) uses §4.2 once #149 emits `Bounce`/`Penetration`; #196/#197 add mortar smoke
   streamers.
4. **#355 follow-ups**: the validator's two readability cross-checks (#368, first), then the Unreal
   lane reads `readability.*` of §7.5 instead of the #341 renderer constants (#369, no look change).
