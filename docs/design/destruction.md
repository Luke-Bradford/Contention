# Destruction: every weapon against every piece of scenery (v1: #610 designed, not built)

*What the fighting breaks, and what each broken thing does to the rules. Every weapon that can hit the
ground has a defined effect on every scenery class it can hit: craters in the ground, thinned and gapped
hedges, stripped and felled woods, holed and flattened walls and fences, shot-up, burning, flipped and
crushed cars, and buildings damaged face by face down to collapse, so a player can deliberately bring down a
fortified house. Balance lives in one **damage matrix** (weapon × scenery class → points) in data. Every rule
here is sim data (golden rule 3: gameplay never reads visuals); the picture follows the sim through discrete
model swaps. Numbers: `data/combat_rules.json` → `destruction` (sim) and `data/vfx.json` → `destruction`
(presentation caps). Background, sources and why each number: `docs/research/37-destruction.md`. Nothing here
is built; the issues are in §17.*

**v2 (#833, designed, not built): `destruction-v2.md`.** Damage where it lands: wall sections per 2 m bay and storey,
roof cells, storeys that fall on their own, room blasts, grenades, a tank ram, crater depth, rubble spill and ruts,
and the contract the engine hands the art. It changes §8.1 (the face of a direct hit) and §8.2 (a slot's row) there.

**PO direction 2026-12-10:** "Can't have a war game with indestructible terrain when throwing rounds about,
grenades, mortars, tank shells. Everything needs to react and show damage. Might want to take out a building
that is fortified or providing cover; needs to be adaptable scenery."

Read with: `props.md` (prop types and rows), `buildings.md` §19 (building damage, built in #295),
`engineers.md` §1, §6, §7 (breachable cells, the charge, gaps), `vehicles.md` §9 (vehicle paths, tight cells),
`indirect-fire.md` §5 (one blast, every delivery), `combat.md` §1–§3 (LOS, cover).

**Design aim: the battlefield wears, and you can read how.** A car is cover until a tank drives over it or a
shell lands on it; a hay stack is a hiding place until it burns; a wall is a firing line until a gun holes it
or a tank pushes through; a shelled field becomes a crater field men can hide in; a fortified house comes down
if you put enough HE or charges into it. Each change takes something away (cover, concealment, a block on
sight or wheels) or gives something (a lane, a view, a hole to hide in), and each shows as one model swap the
player can read from the strategic zoom. **Fun first:** few states per thing, all forward (nothing repairs
itself in a battle), no randomness (the same hit always does the same), points that add up so the player can
count ("three more rounds and the wall goes"), and nothing that makes a passable cell impassable under a moving
unit. **Realism:** the triggers are the real ones (fragments and blast, armour-piercing hits, fire, a tank's
weight), the effects are the real ones in kind, and times are shortened where the real ones would outlast the
battle.

---

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| scenery class | one column of the matrix: the props `vehicle`, `shed`, `pile`, `bales`; the lines `fence`, `hedge`, `wall`; the cells `forest`, `ground`; and `building` |
| target | what holds damage points: a **prop** p (a polygon map prop, `props.md`, indexed in map file order among polygon props), a **cell** (for `fence`, `hedge`, `wall`, `forest`, `ground`: each cell on its own), or a **building** b with its **faces** (§8) |
| P(t) | the damage points of target t, an integer `0 ≤ P ≤ max_points` |
| state(t) | an index into its class's state list (§4–§8); 0 = as the map made it |
| M[W][c] | the matrix entry: points one round or one impact of weapon W gives class c (§3.2) |
| struck round | a direct-fire shot that hits and then strikes cover (`combat.md` §3.3: `u1 < p`, then `u2 < block_chance`), whether the cover stops it (`CoverHit`) or it goes through |
| impact | an `Impact` of an HE weapon at point I: indirect rounds, direct HE (`agl_40`, tank HE), placed charges (`indirect-fire.md` §3.6, §4, `engineers.md` §6) |
| blast numbers | `inner_m`, `vehicle_hit_m` of the blast as `indirect-fire.md` §5 resolves it (`he.weapons[W]`; `breach.*` for a charge) |
| square(c) | cell c's ground square `[2x, 2x + 2] × [2y, 2y + 2]` in metres |
| d(I, p) | distance from I to the nearest point of any square(c), c a cell of p: per cell `dx = max(2x − Ix, 0, Ix − 2x − 2)`, `dy` likewise, `d² = dx² + dy²`; the minimum over p's cells; 0 when I is inside p. Compared squared, no square root |
| splash k(W) | `destruction.splash_cells[W]`: an impact also damages cells within k cells of cell(I) (§3.3) |
| crusher | a living vehicle whose mobility is in `destruction.crush_mobility` (`tracked`) |
| row | the numbers a cell reads: `cover`, `concealment`, `opacity` (features) or `opacity_per_m` (terrain), `peek`, `mult_foot`, `mult_wheeled`, `mult_tracked`, `height_m` |
| "within k cells" | Chebyshev distance `max(|ax − bx|, |ay − by|) ≤ k` |

## 2. The scenery classes at a glance
| Class | States (rule) | What the player reads | Picture only | Section |
| --- | --- | --- | --- | --- |
| ground | intact → crater (small) → crater (large) | shelled ground is cover for a man in the hole, slow for wheels | scorch, small pocks | §6 |
| hedge | intact → thinned → gapped; crushed → gone | sight and cover thin out; a tank leaves a lane | leaves fall, branches torn | §5 |
| wall | intact → holed → rubble; crushed → gone | heavy cover becomes light; a tank leaves a lane | chips, cracks | §5 |
| fence | intact → down | the climb is gone | bent panels | §5 |
| forest (woods) | intact → stripped → felled | see further, slower going; felled wood is heavy cover | bare, snapped and fallen trees | §7 |
| lone trees | intact → stripped → snapped → felled; a felled trunk lies across cells | a lying trunk is heavy cover, slows men and tanks and **stops wheels** | shake, stripped crown, snapped top, fallen tree | §9, §10 (built, #617) |
| bushes, shrubs | none (dressing only) | none | flattened, thinned | §11 |
| `vehicle` prop | parked → shot up → burning → husk; flipped; crushed | cover until it burns or is crushed | glass, holes, flames | §4 |
| `shed`, `pile`, `bales` | holed / flattened; scattered; burning / burnt / scattered | cover or concealment gone | splinters, burning hay | §4 |
| building | §19 states 0–4 as built, plus **faces** holed and the **half that falls** | the windows that were hit are worse; you choose which side comes down | holes per 2 m section, dust | §8 |
| military wrecks | burning → cold hulk (`wrecks.md`, #1319, designed; not destructible) | cover, sight and an obstacle once cold; smoke and heat while burning | burning hulk | `wrecks.md` |

## 3. Data: `combat_rules.json` → `destruction`
The sim does not read this block until the sim issues of §17; the loader will treat it as optional, as
`breach`: tables without it load, hash and play exactly as before.

### 3.1 Shared keys
| Key | Value | Meaning |
| --- | --- | --- |
| `max_points` | 10000 | cap on every P |
| `flip_points` | 100 | a `vehicle` prop hit by one impact with `M[W].vehicle ≥` this (at the hit distance) is flipped (§4.2) |
| `crush_mobility` | `["tracked"]` | mobilities that crush (§4.3, §5.2, §7) |
| `max_cells_damaged` | 65536 | cap on the entries of the cell damage table (§13, §16) |
| `splash_cells` | `mortar_81` 0, `mortar_120` 1, `mortar_120_guided` 1, `howitzer_152` 2, `howitzer_155` 2, `rocket_122` 1, `cannon_105/120/125` 0, `agl_40` 0, `breach_charge` 1 | k(W) (§3.3); every HE weapon of `he.weapons` plus `breach.weapon` |
| `matrix` | §3.2 | M[W][c] for every `weapons.csv` id that is not kind `sam`; the eleventh column `tree` (§10) is optional |
| `classes` | §4–§8 | per class: its states (each a row, absent = the class's own map row, or `gone`), point thresholds, crush result, timers |

### 3.2 The damage matrix (points per struck round or per impact)
Direct fire gives points only through **struck rounds**, and only heavy cover is ever struck (only heavy cover
has a `block_chance`), so its rows fill only `vehicle`, `pile`, `wall` and `building`; the other cells read 0 and
mean "never reached". HE gives points to everything within reach of the blast.

| W | vehicle | shed | pile | bales | fence | hedge | wall | forest | ground | building |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rifle_556`, `rifle_545`, `rifle_bullpup`, `dmr_762`, `lmg_556` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `gpmg_762` | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `hmg_127` | 7 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| `autocannon_23` | 7 | 0 | 2 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| `autocannon_30` | 11 | 0 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | 3 |
| `autocannon_35` | 13 | 0 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | 3 |
| `at_rocket` | 60 | 0 | 30 | 0 | 0 | 0 | 20 | 0 | 0 | 8 |
| `atgm_light`, `atgm_command` | 60 | 0 | 30 | 0 | 0 | 0 | 20 | 0 | 0 | 10 |
| `atgm_heavy` | 60 | 0 | 30 | 0 | 0 | 0 | 20 | 0 | 0 | 12 |
| `loiter_munition` | 60 | 0 | 30 | 0 | 0 | 0 | 10 | 0 | 0 | 8 |
| `cannon_105`, `cannon_120`, `cannon_125` (HE) | 60 | 60 | 60 | 20 | 10 | 20 | 20 | 20 | 8 | 20 |
| `agl_40` | 60 | 30 | 20 | 20 | 10 | 2 | 2 | 4 | 0 | 0 |
| `breach_charge` | 60 | 60 | 60 | 20 | 10 | 0 | 0 | 10 | 8 | **60** |
| `mortar_81` | 60 | 60 | 60 | 20 | 10 | 8 | 8 | 10 | 8 | 8 |
| `mortar_120`, `mortar_120_guided` | 80 | 60 | 60 | 20 | 10 | 24 | 24 | 30 | 24 | 24 |
| `howitzer_152`, `howitzer_155` | 120 | 60 | 60 | 20 | 10 | 45 | 45 | 60 | 45 | 45 |
| `rocket_122` | 100 | 60 | 60 | 20 | 10 | 40 | 40 | 50 | 40 | 40 |

- Small arms and MGs against cars: `1 + 2 × pen` (rifles 1, GPMG 3, HMG 7, 30 mm 11), so a heavier gun burns a
  car sooner (§14.1). Rifles and the GPMG do nothing to walls and houses (`combat.md` §3.2: brick and stone
  stop them); the HMG and the autocannon wear them slowly; rockets and missiles hole a wall at a hit.
- A tank's **AP** shot is fired only at armoured targets, which have no cover: it never strikes scenery. Its HE
  is the cannon row.
- The `building` column for HE weapons equals today's `building_damage.structure_per_hit` (built), except
  `breach_charge`: **60** in place of today's `breach.building_points` 30, so that one engineer squad's three
  charges bring down a village house (§8.5). The sim issue for buildings (§17) switches the reader to the
  matrix and deletes `structure_per_hit` and `building_points` in the same PR (one source of truth).
- `agl_40` 0 on buildings and ground: 40 mm grenades scorch and chip (§11), they do not wreck.
- `breach_charge` 0 on `hedge` and `wall`: a charge on a line makes its gap by `engineers.md` §7 (built), not by
  points.

### 3.3 How points arrive
**Struck rounds** (step 5): the **struck cell** is the first of the target's cover cells (`combat.md` §3.1: T's
own cell, then the cells of the ray walk from T toward the shooter within `los.cover_reach_cells`, in walk
order) whose current row has cover `heavy`. If it is a prop cell: `P(p) += M[W].vehicle` (or `.pile`); a wall
cell: `P(cell) += M[W].wall`. A **garrisoned** target has no cover cells: its building row is the cover, so the
round struck the building: `P(b) += M[W].building` and the face of the soldier's slot cell gets the same (§8).
A vehicle target has no cover: nothing. No RNG draw: everything follows from the draws the shot makes already.

**Impacts** (step 5): for impact I of weapon W, with the blast numbers:
- **props** with a cell within 5 cells of cell(I): if `d(I, p) ≤ vehicle_hit_m`, `P(p) += M[W][type]` (a
  **hit**; and if type is `vehicle` and `M[W].vehicle ≥ flip_points`, p is marked **flip**); else if
  `d(I, p) ≤ inner_m`, `P(p) += ⌊M[W][type] / 2⌋` (**near**);
- **cells:** cell(I) gets `M[W][c]` for its class c (each of `fence`, `hedge`, `wall`: if that is its feature;
  `forest`: if its terrain is forest; `ground`: if it may crater, §6); every other cell within k(W) cells of
  cell(I) (clipped to the grid) gets `⌊M[W][c] / 2⌋`;
- **buildings:** as `buildings.md` §19.3 (cell(I) is a cell of b and `state(b) < 4`): `P(b) += M[W].building`
  (that is D(b)), and the face of b nearest I gets the same (§8).

Points are added at once, but **states change only in the destruction step** (step 6, §12), so every shot and
blast of a tick meets the rows as they were at its start (the round that holes the wall still met the wall).

**State** of a target in the destruction step: the highest state whose `points` threshold is `≤ P(t)`, if
higher than its current one; plus the special results (flip, crush, timers) of each class. **Every state
change goes to a higher index.** A target changes at most n − 1 times a battle.

**Passability never shrinks:** for every state and every mobility, if state 0's multiplier is above 0, the
state's is too (`gone` reads the terrain alone). A path in flight never meets a cell it can no longer enter
(validator, §17). The one designed exception, felled trunks on roads, is built (§10).

## 4. Props: cars, sheds, piles, bales
State 0's row is the `props.json` row. A state's row applies to every cell of the prop. Rows below:
cover / concealment / opacity / peek / foot / wheeled / tracked / height; "—" = impassable.

**`vehicle`** (car, tractor, trailer). Thresholds: 12 → `shot_up`, 60 → `burning`. Flip → `flipped`;
crush → `crushed`. `burning` lasts 120 s, then `husk`.

| # | id | Row | What it means |
| --- | --- | --- | --- |
| 0 | `parked` | heavy / 0.3 / 0.5 / peek / ×2.0 / — / ×2.0 / 1.5 m | as `props.md` |
| 1 | `shot_up` | state 0's row | glass out, tyres flat: a **warning**, no rule changes |
| 2 | `burning` | **none** / 0.3 / 0.5 / peek / **×6.0** / — / ×2.0 / 1.5 m | nobody shelters at a burning car; paths go round it |
| 3 | `husk` | heavy / **0.2** / **0.3** / peek / ×2.0 / — / ×2.0 / 1.3 m | burnt out: the engine block still stops rounds; you see through the cabin |
| 4 | `flipped` | heavy / 0.3 / **1.0** / peek / **×3.0** / — / ×2.0 / 1.8 m | on its roof or side: a screen, hard to climb |
| 5 | `crushed` | **none** / 0.1 / **0** / no peek / ×1.5 / — / **×1.0** / 0.6 m | flat: **no longer cover**, a tank rolls on |

**`shed`** (garden shed, bus shelter). 20 → `holed`, 60 → `flattened`; crush → `flattened`.

| # | id | Row | What it means |
| --- | --- | --- | --- |
| 0 | `standing` | light / 0.5 / 1.0 / no peek / — / — / ×3.0 / 2.4 m | as `props.md` |
| 1 | `holed` | light / **0.4** / **0.5** / no peek / — / — / ×3.0 / 2.4 m | planks blown out: you see through it |
| 2 | `flattened` | **none** / 0.1 / **0** / no peek / **×1.5** / — / ×1.0 / 0.5 m | a heap of boards: walk over it |

**`pile`** (woodpile, manure heap). 60 → `scattered`; crush → `scattered`.

| # | id | Row | What it means |
| --- | --- | --- | --- |
| 0 | `stacked` | heavy / 0.4 / 0.5 / peek / ×2.5 / — / ×1.5 / 1.4 m | as `props.md` |
| 1 | `scattered` | **light** / 0.2 / **0** / peek / ×1.5 / — / ×1.0 / 0.6 m | spread flat: lie behind it, it stops nothing |

**`bales`** (round bales, hay rick). 10 → `burning`; crush → `scattered`. `burning` lasts 300 s, then `burnt`.

| # | id | Row | What it means |
| --- | --- | --- | --- |
| 0 | `stacked` | light / 0.6 / 1.0 / peek / ×3.0 / — / ×1.5 / 2.4 m | as `props.md` |
| 1 | `burning` | **none** / 0.6 / 1.0 / peek / **×6.0** / — / ×1.5 / 2.4 m | hay catches from any blast close by; still hides what is behind it |
| 2 | `scattered` | none / 0.2 / **0** / no peek / ×1.5 / — / ×1.0 / 0.8 m | a tank drove through it |
| 3 | `burnt` | **gone** | an ash patch: the cell reads its terrain alone |

### 4.1 Flip, crush, timers
- **Flip:** a `vehicle` marked flip this tick (§3.3) goes to `flipped` if that is higher than its state.
- **Crush** (crush step, §12): for each crusher in soldier index order whose cell at the end of this tick's
  movement differs from its cell at the start of it: if the new cell is a cell of prop p, p goes to its crush
  state if that is higher, at once. Only the cell its position is in counts (a clipped corner is not crushed).
  Wheeled vehicles never enter a prop cell; infantry crush nothing.
- **Timer:** a state with `lasts_s` goes to `then` in the first destruction step with
  `tick − stateTick(p) ≥ round(lasts_s × 20)`.
- **One step, one result:** in the destruction step, p's new state is the highest of: the threshold state of
  P(p), `flipped` if marked, `then` if the timer is up. One `PropDamaged` (p, state) even if states were skipped.

**Map starting states.** A map entry may name its prop's state: `"state": "<id>"`, any state of its type
without `lasts_s` (absent = 0). Map 01's `village_car_burnt` becomes `"state": "husk"` (drawn burnt today, it
plays as a parked car). Loaded with `P = 0`, `stateTick = 0`, no event. The prop sim issue adds the key to the
map loader, `data/schema/map.schema.json` and map 01 in one PR (the loader rejects unknown keys).

**Realism vs fun:** a real car fire burns 20–40 minutes and a hay stack for hours (research §2, §4): 120 s and
300 s deny the cover for one phase of a fight without the village burning for the whole battle. Real cars
rarely catch fire from rifle fire; letting 60 struck rifle rounds do it means cover is never permanent under
sustained fire. No fire spreads: props stand 2 cells from everything (`props.md` §4), and there is no fire model
(§18).

## 5. Walls, hedges and fences (per cell)
Each line cell holds its own points and state. Thresholds and rows:

| Feature | # | State | Points | Row |
| --- | --- | --- | --- | --- |
| `wall` | 0 | intact | 0 | heavy / 0.3 / 0 / peek / ×3.0 / — / ×2.5 / 1.2 m (as built) |
| | 1 | `holed` | 20 | **light** / 0.3 / 0 / peek / ×2.0 / — / ×2.0 / 0.8 m |
| | 2 | `rubble` | 60 | light / **0.2** / 0 / peek / **×1.5** / — / ×1.5 / 0.4 m |
| `hedge` | 0 | intact | 0 | light / 0.6 / 1.0 / peek / ×4.0 / — / ×2.0 / 2.0 m (as built) |
| | 1 | `thinned` | 20 | light / **0.4** / **0.5** / peek / ×3.0 / — / ×2.0 / 1.6 m |
| | 2 | `gapped` | 60 | **none** / 0.2 / **0** / no peek / ×1.5 / — / ×1.2 / 0.6 m |
| `fence` | 0 | intact | 0 | none / 0.1 / 0 / no peek / ×2.0 / — / ×1.0 / 1.2 m (`props.json`) |
| | 1 | `down` | 10 | **gone** |

- **Wheels still stop at a holed, rubble, thinned or gapped cell:** a hole 2 m wide made by a shell is not a
  vehicle lane (`vehicles.md` §9.3 wants 3 cells, and wheels through a 1-cell gap would take it at tight-cell
  cost). Infantry cross easily, and the defender's cover there is worse or gone.
- **Crush** (§12 crush step): a crusher whose new cell c is a line cell (any state but gone): every cell within
  `crush_half_cells` (1) of c that is a line cell becomes **gone** (no feature). A tank crossing a straight wall,
  hedge or fence leaves a **3-cell (6 m) gap** that wheels can use, the breach gap of `engineers.md` §7. A tank
  driving along a line flattens it as it goes.
- **Breaching** (changes `engineers.md` §1, §7): a wall or hedge cell in any state but gone is **breachable**,
  and a charge's gap takes every such cell within `gap_half_cells` of A. A gone cell is skipped, as today.
- Elevated rays ignore `thinned` and `gapped` as they ignore `hedge` (`buildings.md` §7.2).

**Realism vs fun:** HE holes field walls and tears hedges; a tank's weight flattens a field wall or pushes
through a field hedge (Normandy bocage needed cutters; our hedges are field hedges, research §5). A tank that
opens lanes changes the map, which is the fun; engineers keep their job (lanes without exposing a tank, houses).

## 6. Ground: craters
A cell **may crater** when its terrain is not `water`, it is not a building cell and it has no feature (a prop
or line cell keeps its feature's row; the crater waits under it and shows if the feature goes). Thresholds:

| # | State | Points | Overlay |
| --- | --- | --- | --- |
| 0 | none | 0 | |
| 1 | `crater` | 8 | cover **light**, concealment 0.2, foot ×1.2, wheeled ×1.5, tracked ×1.1 |
| 2 | `crater_large` | 40 | cover **heavy**, concealment 0.3, foot ×1.5, wheeled ×3.0, tracked ×1.3 |

The overlay **combines with the terrain row** of the cell: cover = the better of the two, concealment = the
larger, each multiplier = terrain × overlay (then capped at 15.9 as `maps.md` §4), `opacity_per_m` from the
terrain. Like terrain cover, a crater protects only the man **in** it (`combat.md` §3.1: the cover cells'
features count, but terrain only for T's own cell). Cover seekers pick crater cells as they pick any cell
(`formations.md` §11.4 ranks by `coverAgainst`), so a squad halting in a shelled field drops into the holes.

An 81 mm bomb or a tank HE round makes one small crater; a 120 mm bomb a small crater and 8 more round it
(splash 1, ⌊24 / 2⌋ = 12 ≥ 8); a 155 mm shell a large crater and a ring of 24 small ones (splash 2,
⌊45 / 2⌋ = 22). **Realism:** a 155 crater is 3–5 m across and 1–1.5 m deep, real cover against
small arms (research §3). **Fun:** artillery makes the ground it hits better for the infantry that take it
next, so shelling a field has a cost.

## 7. Woods (forest cells)
| # | State | Points | Row (replaces the `forest` terrain row in that cell) |
| --- | --- | --- | --- |
| 0 | intact | 0 | light / 0.5 / `opacity_per_m` 0.02 / ×1.8 / — / ×3.0 (as built) |
| 1 | `stripped` | 20 | light / **0.3** / **0.01** / **×2.2** / — / ×3.0 |
| 2 | `felled` | 80 | **heavy** / 0.3 / **0.005** / **×3.0** / — / **×4.0** |

Crush: a crusher whose new cell is a forest cell in state 0 makes it `stripped` (a tank lane through a wood is
see-through). Craters also form in forest cells (§6; the overlay combines with this row).

Crowns and branches come down: you see further and are seen more, and men slow down. Two 155 mm hits in one
place fell the wood: trunks on the ground, heavy cover, slow going even for tanks. A 155 strips 25 cells
(100 m²) a hit; 81 mm bombs need two in one cell. **Realism:** the Hürtgen and the Somme woods after shelling
(research §6). **Fun:** shelling a wood costs whoever wanted to hide in it, both sides.

## 8. Buildings: faces, the half that falls, and how to bring one down
The whole-building rules of `buildings.md` §19 stay (points D(b), states 0–4, floors, capacity, collapse rolls,
ruin cells). This section adds **where** the damage is, as sim state, so that the windows the enemy shot at
are the worse ones and the player chooses which side comes down.

### 8.1 Faces
The faces of b are the edges of its polygon, in file order (face f from vertex f to vertex f + 1). Each facade
cell (`buildings.md` §1) **belongs to** the face nearest its centre (point-to-segment distance; ties: lower face
index). Each face holds points F(b, f). Every point added to D(b) is also added to one face:
- an impact: the face nearest I (point-to-segment; ties: lower index);
- a struck round on a garrisoned soldier: the face of his slot cell.
F is capped at `max_points` and never decreases. Faces are not capped by SP(b): a face can hold more points
than the building.

### 8.2 Holed faces
A face with `F(b, f) ≥ building.face_holed_points` (20) is **holed**: a soldier on a slot of a facade cell of
that face reads the cover row and `he_inside` of state `max(state(b), 2)` (`buildings.md` §19.2: 0.45 / 0.5 /
2 / 0.45 / 2.5 and 0.7), not of state(b). The windows that took the fire are worse places to stand; the
garrison reslots as built (`buildings.md` §6.3) only when its threat changes, so the player who watches the badge
moves them. A face is holed from the tick after the points arrive (destruction step), with `BuildingFaceHoled`
(b, f).

### 8.3 The half that falls (state 3)
Split b's bounding box across its long side: if `width ≥ height` (x extent ≥ y extent) the split line is
`y = (ymin + ymax) / 2`, else `x = (xmin + xmax) / 2`. The two **halves** are the low side and the high side.
A face belongs to the half its midpoint is in (a midpoint on the line belongs to neither). When b **reaches**
state 3 (`buildings.md` §19.5), the half whose faces hold more points **falls** (a tie: the low half); stored
as `fallenHalf(b)`. From then on, facade cells whose centre lies strictly in the fallen half have no slots:
`slots_3(b) = |facade cells not in the fallen half| × floors_3(b)`. In §19.5 step 4, a man whose slot cell is
in the fallen half loses his slot too and is reslotted with the others (he crawls to a standing wall). The
collapse roll stays one roll for every man inside (§19.5 step 2). State 4 is the ruin as built.

### 8.4 Struck rounds wear buildings
`buildings.md` §19.3's "small arms … add nothing" becomes the matrix: rifles and the GPMG 0, the HMG 1, autocannon
2–3, rockets and missiles 8–12 per struck round on a garrisoned soldier (§3.2). HE is unchanged except the
charge (60). An IFV's 30 mm on a held house: 3 points per struck round, about 44 struck rounds to ruin a village
house (48 for `village_house_1`); it holes the face it fires at after 7.

### 8.5 What it takes to bring a house down (map 01, `village_house_1`: SP 144, states at 22 / 58 / 101 / 144)
| Means | Points each | `structural` | `partial_collapse` | ruined |
| --- | --- | --- | --- | --- |
| tank HE (`cannon_120`) in the footprint | 20 | 3 rounds | 6 | 8 |
| breaching charges (one engineer squad has 3) | 60 | 1 | 2 | **3** |
| 155 mm hits | 45 | 2 | 3 | 4 |
| 81 mm bombs in the footprint | 8 | 8 | 13 | 18 |
| 120 mm bombs | 24 | 3 | 5 | 6 |
| ATGM struck rounds (garrison fired at) | 10 | 6 | 11 | 15 |
| 30 mm struck rounds | 3 | 20 | 34 | 48 |

The house's outline and SP are #667's (`map01-buildings.md` §4: real-sized houses, `points_per_cell_floor` 2,
so the counts stay near the ones tuned here on the first, larger outline). The church (SP 378): 19 tank rounds,
7 charges (more than two engineer squads), 9 155 mm hits. A fortified
house is a target you can take away, and the cost is counted in rounds and charges the player can see on the
badge (§13). Each step takes away what `buildings.md` §19.4 lists: the upper floor and its view, half the room,
then the house; its men take the collapse rolls, and the rubble (§19.7: heavy cover, foot ×3) is the next
position.

**Realism vs fun:** a 120 mm HE round blows a hole in a brick house but seven do not level it in reality
(research §7); a 155 battery does. Fun first: eight tank rounds in a minute bringing a house down is what makes
"take out that strongpoint" a decision with a price, which the PO asked for.

## 9. Lone trees (avenue, yard, orchard, churchyard)
Outside the woods, trees are `small` dressing (`map01-dressing.md` §2). Until #617 the sim did not know them;
since then the trees the map lists in `trees` (§10) are sim objects, and the dressing draws those instead of
choosing its own. A standing tree has no effect on sight, cover or movement (it is a trunk 0.5 m across; the
crown is picture); it matters once it falls. Trees of the woods are not in `trees`: the forest cells are their
sim (§7). The cosmetic layer (§11) still shakes and strips crowns from sim impacts.

## 10. Lone trees and felled trunks across roads (built: #617)
A tree is a point with points, a state and, once it falls, a trunk of cells along the ground.
- **Map entries:** the optional top-level `trees` array of `map.json`: `{id, at: [x, y] (metres, decimals
  allowed), height_m, asset}` (`map.schema.json`; the validator's tree checks, #639: unique ids, on the map,
  `asset` a dressing asset with `crown_radius_m`, `height_m` inside its range, on a cell with no feature and no
  water, road, track or forest terrain, one to a cell, at most 1,024). *Differs from the first draft of this
  section:* the entries are not `features` entries (the validator and the tools read a feature's `asset` as a prop and expect a
  polygon or a line). File order is the sim's tree index. Map 01 holds 139 since #696 (123 after #682, 111 before; `simcore/tools/gen_map01_trees.py`
  placed them by the dressing's rules (since #685 it keeps the file's trees and `--regen` places them again), `map01-dressing.md` §2.6 and §2.6.1): **57 avenue limes** (east side only,
  since the power line took the west: the "about 115" counted two sides) and **54 others** (23 open-ground birches, 12
  fruit trees, 6 snags, 4 alders, 3 ridge birches, 2 churchyard limes, 2 willows, 2 yard trees), and since #682 12 more fruit trees in the plots (`tree_plot_*`,
  `map01-plots.md` §3; `tree_fruit_002` moved), so 24 fruit trees; since #696 10 more fruit trees, 2 yard trees and
  4 Scots pines (`tree_pine_yard`) in orchard blocks and yards (`map01-village-density.md` §3.4; `tree_plot_e3_1`
  moved), so 34 fruit trees, 4 yard trees. The woods' ~4,100 trees, the hedge standards
  and the small objects are not in it.
- **Points** from the matrix column `tree` (= the forest column's numbers, §3.2), like a cell (§3.3): a tree in
  cell(I) gets `M[W].tree`, a tree in another cell within `splash_cells[W]` cells (Chebyshev, clipped) half,
  rounded down. States (`classes.tree`): `standing` 0, `stripped` 20 (picture only), `snapped` 40 (the top half
  falls), `felled` 80 (the whole tree falls). A crusher entering the tree's own cell fells it (below). Every
  change goes up; one `TreeDamaged` per tree per step.
- **Fall direction**, fixed when the tree first reaches snapped or felled: away from the **heaviest impact of that
  tick** (the first queued on a tie), the vector from I to the tree point, rounded to the nearest of 8
  directions (E, NE, N, NW, W, SW, S, SE = index 0..7); a vector of length 0 and any tie go to the lower index.
  A crusher: the sign of its cell step. A tree keeps its direction when snapped goes on to felled.
- **Trunk cells:** the walk from the tree's own cell along the direction for `n = ceil(length / 2 m)` cells
  counting that cell (min 1; snapped `length = height_m / 2`, felled `height_m`), stopping before the grid's edge
  and before a cell that has a feature of its own: a building or its ruin, a wall, hedge or fence, a prop, another
  tree's trunk (so a tree falling onto another's trunk has a shorter one, maybe none). Its own earlier cells do not
  stop it: felled keeps the snapped cells and adds the rest. Each cell reads the **trunk row**, one per state
  (`snapped`, `felled`): heavy cover / concealment 0.3 / opacity 0 / peek / foot ×2.0 / **wheels —** / tracked ×1.5 /
  height 0.8 m (a low feature: an elevated man sees over it). A trunk is not breachable (`engineers.md` §1).
  A crater under a trunk waits for it to be cleared (§6).
- **Passability never shrinks** (§3.3) has this one exception: a trunk on a road or open ground closes the cell to
  wheels. Foot and tracks still cross (the validator holds foot and tracked above 0 for the tree class).
- **Re-pathing:** after the step that lays a trunk (steps 6 and 8), every squad, in index order, that is moving
  with a **wheeled** leader and either waits for its path or has waypoints (from the next one on, with the
  leader's cell as the start) whose hops cross a cell wheels cannot enter, plans again to the same destination, as
  a fresh Move order does (it holds while the search runs; with no way it halts and `MoveFailed` goes out). A leader
  standing on a cell that closes under him is not blocked by it: the search accepts an impassable start. Tracked
  and foot squads keep their paths.
- **Clearing:** a crusher whose cell changes into a trunk cell clears **every cell of that trunk** at once (the cells
  read their terrain again; `TreeCleared`); the tree stays in its state (a stump), `cleared` is set. In the same
  crush step that crusher then fells a tree standing in that cell if it is below felled (so entering a tree's
  cell: the trunk laid ahead of it, its next cell clears it). A cleared tree that more HE takes to felled lays its
  trunk again. Engineers clearing trunks wait (§18).

**Realism vs fun:** a felled tree across a country road stops a truck and not a tank or a man on foot; the player's
detour or the engineer's saw is the price of cover that burns or falls. Counted in points, as everything here: two 155 mm
hits fell a tree, a tank drives through one.

## 11. The cosmetic layer (no rules, nothing read back)
Driven only by sim events and reads; nothing here changes a result, a hash or the RNG. Caps: `vfx.json` →
`destruction` (§16).
- **Debris:** at a prop, line or forest state change and at building states 3–4 and holed faces: a burst of
  pieces (Chaos only for these, at most `debris_bodies_live` bodies, each frozen to a static mesh after
  `debris_life_s`); every other change gets a sprite burst.
- **Dust:** a puff at every swap (`readability.pale_dust`).
- **Scorch:** every impact leaves a scorch decal sized by `blasts.<W>.decal_m` (built, `combat-vfx.md` §5); a
  crater cell draws a crater mesh under it.
- **Chips:** bullet pocks at the struck cell (named by the sim on `CoverHit` and struck `Hit`, §13) on walls,
  cars and building faces (at the slot's window); at most `chips_live`, oldest first. Rounds that miss leave
  dust kicks as built (`combat-vfx.md`).
- **Building sections:** each face is cut into 2 m sections (one per facade cell of that face). An impact
  marks the section nearest I: 1 → windows out and scorch, 2 → a hole piece through the wall. The state
  meshes (`buildings.md` §19.11, #297) keep these pieces where a wall still stands; state 3 draws the mesh of
  the fallen half (two state-3 meshes per building asset: low half down and high half down, §8.3).
- **Fire:** flames and a smoke column on `burning` props (no sim smoke, §18), at most `fires_live` in full.
- **Foliage:** hedges, woods, bushes and lone trees within `foliage_shake_m` of a blast shake for
  `foliage_shake_s` (at most `shake_sources_live` blasts at once). A lone tree within its crown radius + the
  blast's `inner_m` of an impact with `M[W].forest ≥ tree_strip_points` swaps to a stripped crown and stays so;
  with `M[W].forest ≥ 2 × tree_strip_points`, to a snapped one. Bushes inside the blast's `inner_m` swap to a
  flattened variant.
- **Wood interior:** every dressing tree whose trunk stands in a `stripped` forest cell swaps to a stripped
  variant, one in three (`index mod 3 = 0`) to a snapped one; in a `felled` cell, to a fallen one lying away
  from the cell's first impact (or along the crusher's heading).

## 12. Order of a tick (adds to `buildings.md` §11, §19.8, `engineers.md` §10)
5. Shots: struck-round points (§3.3). Impacts and charge blasts: impact points, flip marks (§3.3).
6. Apply; **the destruction step**, in this order: the building damage step (`buildings.md` §19.5, with §8.2 and
   §8.3); props in index order (§4.1, timers included); line, forest and ground cells in cell index order
   (`y × width + x`); charge gaps (`engineers.md` §7, as built). If any cell's row changed this step: its costs
   are rebuilt (`rebuildCostsAt`) and the pathfinder refreshed **once** (`refreshCosts`).
7. Decay, states, broken and rallied as built (collapse points included).
8. Movement; then **the crush step** (crushers in soldier index order: props §4.1, lines §5, forest §7), costs
   rebuilt and refreshed once if anything changed; then a.–d. as built and the take-cover step.

### 12.1 Edge cases
| Case | Rule |
| --- | --- |
| Impact outside the grid | no points anywhere |
| Two impacts on one target in a tick | points add; one state change to the highest state reached (one event) |
| A blast kills the men behind a car and burns it | the blast resolves with the old row (step 5); the car burns in step 6 |
| A struck round on a target that changes state this tick | its points count; the shot used the old row |
| A prop's or cell's cover drops while men use it | they stay (`formations.md` §11.6: no re-seek); the player moves them |
| A crusher parked on a prop or line cell from spawn | crushes only when its cell changes; one killed in the movement step did not move |
| A cell already gone | takes no more line points; a crater under it shows (§6) |
| A charge where a tank already made the gap | `engineers.md` §7 as built: fewer or no gap cells; the blast still happens |
| A building already ruined | takes no more points; its faces keep theirs (for the rubble's look) |
| A building loaded damaged from a battle file | no face points (§8.1 starts at 0); if loaded in state 3, the low half has fallen |
| `burning` and smoke | flames and smoke of props are picture only (§18); buildings burn by `building-fire.md` (#714) |
| Campaign | v1: props, cells and faces reset between battles; buildings keep §19.10. Persistence: #618 |
| Reference runs | §13 |

## 13. New state, events, read API, hash
- **State** (in `World::stateHash()` and the snapshot round trip): per prop `P`, `state`, `stateTick`; per
  building the face points `F(b, f)` and `fallenHalf(b)` (none / low / high); a **cell damage table**: for every
  cell that has any points, `{cell index, P, state}` per class it holds (line, forest, ground), kept sorted by
  cell index and hashed in that order. A line cell crushed or breached away holds its class's **gone state**:
  `fence` its own `down` (1); `wall` and `hedge`, which list no gone state, one past their last (3). The read is
  `cellGoneState(class)`; per lone tree (§10) `P`, `state`, the fall direction, `cleared` and the
  trunk's cells. Flip marks and the tick's heaviest impact per tree are transient.
- **Events** (output only): `PropDamaged` (p, state); `TreeDamaged` (tree, state) and `TreeCleared` (tree); `CellDamaged` (cell, class, state; one per cell whose
  state rose this step; the crush step's cells too). A **ground** entry whose crater does not show (water, a
  building cell, a cell that still has its feature, §6) rises with no event: the cell's own line, forest or prop
  event covers it, and `cellState(c, ground)` tells the presentation where a crater will show once the
  feature goes (T-DESTR-8: `cannon_120` on a wall cell gives one `CellDamaged`, the wall's, although the
  ground under it reaches `crater`); `BuildingFaceHoled` (b, f); `BuildingDamaged` as built.
  `CoverHit` and `Hit` gain the **struck cell** when the round struck cover. Charges keep `Breached`.
- **Read API:** `propCount()`, `propState(p)`, `propPoints(p)`; `cellState(c, class)`, `cellPoints(c, class)`, `cellGoneState(class)`, `cellDamages()` (the table);
  `buildingFacePoints(b, f)`, `buildingFaceHoled(b, f)`, `buildingFallenHalf(b)`; `featureAt(c)` none for gone
  cells; `treeCount()`, `treeState(t)`, `treePoints(t)`, `treeFallDir(t)` (-1 until it falls, then 0..7),
  `treeCleared(t)`, `treeTrunk(t)` (cells), `treeAt(t)`, `treeCell(t)`, `treeHeightM(t)`.
- **RNG:** none. No rule here draws a number.
- **Data hash:** the `destruction` block joins `DataTables::contentHash()` when the sim reads it.
- **Reference hashes:** with the block loaded every `--data` hash moves once; runs with HE, struck heavy cover
  or tanks crossing lines also play differently (map 01 battle, `hold_wall`, AI vs AI, the slice). The lead
  re-records them; each sim PR runs the slice soak (T-DESTR-16).

## 14. Worked examples
### 14.1 Struck rounds: a man behind `village_car_street` (calm shooter, clear line apart from the car)
Hit `p × 0.6` (heavy), struck share 0.5 (`combat.md` §3.3, §3.4).

| Shooter | p | struck per shot | M | `shot_up` (12) | `burning` (60) |
| --- | --- | --- | --- | --- | --- |
| rifle squad, 7 × `rifle_556`, 200 m (7 shots/s) | 0.215 | 0.0645 | 1 | 12 struck: 186 shots, ~27 s | 60 struck: 930 shots, ~133 s |
| `gpmg_762`, 300 m (3.33 shots/s) | 0.19 | 0.057 | 3 | 4 struck: 70 shots, ~21 s | 20 struck: 351 shots, ~105 s |
| `hmg_127`, 300 m (2.5 shots/s) | 0.188 | 0.0564 | 7 | 2 struck: 36 shots, ~14 s | 9 struck (63): 160 shots, ~64 s |
| `autocannon_30`, 300 m (3.33 shots/s) | 0.4125 | 0.124 | 11 | 2 struck: 16 shots, ~5 s | 6 struck (66): 49 shots, ~15 s |

### 14.2 HE on a car (cells (260, 242..243): square x 520–522, y 484–488)
- `mortar_81` (inner 3, vehicle hit 2) at (517.5, 486.0): d 2.5, near: +30 → `shot_up`.
- `mortar_81` at (523.0, 489.0): d 1.41, hit: +60 → `burning`; `husk` 120 s later.
- `howitzer_155` (inner 8, vehicle hit 4) at (524.0, 486.0): d 2, hit: +120 ≥ 100 → `flipped`.
- `cannon_120` HE inside the car: +60 → `burning` (60 < 100: a tank's HE does not flip it).

### 14.3 A tank through the east field wall
An MBT crossing `wall_east_field` (cells y 220): the tick its position enters wall cell (x, 220), cells
(x − 1..x + 1, 220) are gone: foot / wheeled / tracked 58 / — / 56 → 19 / 26 / 22 (`engineers.md` §7; the two
end cells border the wall and cost 208 for wheels, tight): a vehicle lane, and 6 m of the firing line gone.

### 14.4 Tank HE at men behind a wall
`cannon_120` HE at a rifleman in cover at a wall: a round landing in the wall cell holes it (20): heavy → light
there; one landing in the next cell gives the wall nothing (splash 0). Three rounds in one cell make rubble.
The wall is chewed away where the tank aims.

### 14.5 Shelling a wood
50 m of wood along a row (25 cells, ℓ 2 m): opacity 1.0, blocked. One 155 mm hit in the middle strips 5 cells of
that row: 20 × 0.04 + 5 × 0.02 = **0.9**, open (barely).

### 14.6 A 155 mm shell on a field
Cell(I) +45 → `crater_large` (heavy cover for a man in it; field wheeled 2.0 × 3.0 = ×6.0 → 96); the 24 cells
round it +22 → `crater` (light). A squad halting there drops into the holes.

## 15. Tests the sim must pass (T-DESTR)
Grid **G0**: 64 × 64 cells of `open` (128 m). Car **C0**: a `vehicle` polygon `[[50,50],[52,50],[52,54],[50,54]]`:
cells (25, 25), (25, 26); square x 50–52, y 50–54. Map rules are not applied to test grids. Impacts use the
T-HE hook (`indirect-fire.md` §10), one per tick unless stated. Test hooks (same code as the rule): "add P
points to t", "set state". Soldiers have 1,000 hp unless stated. Costs on open, foot / wheeled / tracked
(`maps.md` §4, × 16, rounded; away from tight cells).
- **T-DESTR-1 (loader):** `destruction` loads; each fails naming the path: a missing matrix row or column; a
  state threshold not ascending; a crush or `then` state with a lower or equal index; `lasts_s` without `then`;
  an unknown class; a `splash_cells` key that is not an HE weapon. Tables without the block: T-DESTR-2's run
  gives no `PropDamaged`, and the World hash equals the same run on tables from before the sim issue.
- **T-DESTR-2 (struck rounds on a car):** rifleman T at (49, 53) (cell (24, 26)), `rifle_556` shooter Q at
  (101, 53), calm, firing until 70 struck rounds. `PropDamaged` (0, 1) on the tick of the 12th `CoverHit`, with
  P 12; (0, 2) on the tick of the 60th, P 60; no `CoverHit` after that tick (cover none). Each `CoverHit` names
  struck cell (25, 26). With `hmg_127`: (0, 1) at P 14, (0, 2) at P 63 (its rounds go through: struck `Hit`s).
- **T-DESTR-3 (struck cell):** a wall line along cells (25, 20..30) and C0 at cells (26, 25..26)
  (`[[52,50],[54,50],[54,54],[52,54]]`): every `CoverHit` of the rifle run names the wall cell (25, 26), C0 gets no
  points, and the wall cell stays at P 0 (`M[rifle_556].wall` = 0). With `hmg_127`: the wall cell gains 1 per
  struck round, C0 nothing. An `mbt` target: nothing anywhere.
- **T-DESTR-4 (impacts on a car):** fresh C0 per row; state at the end of the tick:

  | W | I | d | points | state |
  | --- | --- | --- | --- | --- |
  | `mortar_81` | (47.5, 52) | 2.5 | 30 | 1 |
  | `mortar_81` | (53, 55) | 1.414 | 60 | 2 |
  | `mortar_81` | (54, 52) | 2.0 | 60 | 2 (inclusive) |
  | `mortar_81` | (55.5, 52) | 3.5 | 0 | 0, no event |
  | `howitzer_155` | (55, 52) | 3.0 | 120, flip | 4 |
  | `howitzer_155` | (56.5, 52) | 4.5 | 60 | 2 |
  | `rocket_122` | (54, 52) | 2.0 | 100, flip | 4 |
  | `mortar_120` | (54, 52) | 2.0 | 80 | 2 (80 < 100) |
  | `cannon_120` | (51, 52) | 0 | 60 | 2 |
  | `agl_40` | (52.4, 52) | 0.4 | 60 | 2 |
  | `agl_40` | (52.8, 52) | 0.8 | 30 | 1 |

  `mortar_81` at (47.5, 52) and `howitzer_155` at (55, 52) on one tick: one `PropDamaged` (0, 4). C0 given 50
  points, then `mortar_81` at (47.5, 52): P 80, state 2, one event. A burning C0 hit at (53, 55): stays 2, no
  event. The RNG state after an impact next to C0 equals a twin run's with the impact 60 m from any prop (no
  soldiers near either).
- **T-DESTR-5 (timers):** C0 set `burning` on tick t: state 2 through t + 2,399, state 3 and `PropDamaged` (0, 3)
  on t + 2,400. Bales on C0's cells set `burning` on t: state 3 (`burnt`) on t + 6,000.
- **T-DESTR-6 (crushing props):** an `mbt` ordered to (51, 51) from (51, 21): `PropDamaged` (0, 5) on the first
  tick its position is in a C0 cell. A wheeled vehicle ordered there never enters; a rifle squad walking through:
  nothing. An `mbt` through `burning` bales: `scattered` (2).
- **T-DESTR-7 (prop rows):** `props.md` §3's LOS grid (O (10, 50), T (110, 50)) with one vehicle cell at (60, 50)
  in each state 0–5: opacity 0.5, 0.5, 0.5, 0.3, 1.0 (blocked), 0; at (108, 50) `flipped` → 0 (peek); two `husk`
  cells (60, 50), (61, 50) → 0.6, clear. T-PROP-4's cover layout (class / concealment): vehicle heavy / 0.3,
  heavy / 0.3, none / 0.3, heavy / 0.2, heavy / 0.3, none / 0.1; shed `holed` light / 0.4, `flattened` none / 0.1;
  pile `scattered` light / 0.2; bales `burning` none / 0.6, `scattered` none / 0.2, `burnt` none / 0. Costs:
  vehicle 38 / — / 45 (`parked`, `shot_up`, `husk`), 115 / — / 45 (`burning`), 58 / — / 45 (`flipped`),
  29 / — / 22 (`crushed`); shed — / — / 67 (`standing`, `holed`), 29 / — / 22 (`flattened`); pile 48 / — / 34,
  29 / — / 22; bales 58 / — / 34, 115 / — / 34, 29 / — / 22, 19 / 26 / 22 (`burnt`).
- **T-DESTR-8 (lines, HE):** G0 with a wall `[[61,21],[61,81]]` (cells (30, 10..40)), a hedge `[[81,21],[81,81]]`
  (column 40) and a fence `[[101,21],[101,81]]` (column 50); a fresh grid per bullet:
  - `cannon_120` at (61, 51) → (30, 25) `holed` (P 20), one `CellDamaged` (the ground entry under it reaches `crater`, P 8, with no event:
    the wall keeps its row, §6, §13); at (63, 51) → nothing (not a wall
    cell, splash 0);
  - `mortar_81` at (61, 51): P 8, no event; three of them: P 24, `holed` on the third;
  - `howitzer_155` at (63, 51) (cell (31, 25)): wall cells (30, 23..27) +22 each → 5 `holed`; then
    `howitzer_155` at (61, 51): (30, 25) P 67 → `rubble`; (30, 23), (30, 24), (30, 26), (30, 27) P 44, still
    `holed`; (30, 22) and (30, 28) unchanged;
  - `cannon_120` at (81, 51) → (40, 25) `thinned`; `howitzer_155` at (81, 51) → (40, 25) `thinned` and
    (40, 23), (40, 24), (40, 26), (40, 27) `thinned`; a second `howitzer_155` there → (40, 25) P 90 `gapped`;
  - `agl_40` at (101, 51) → (50, 25) gone; `mortar_120` at (103, 51) → nothing on the fence (cell (51, 25) is
    open; splash gives the fence cells ⌊10 / 2⌋ = 5 < 10).
  Rows: `holed` 38 / — / 45, light / 0.3; `rubble` 29 / — / 34, light / 0.2; `thinned` 58 / — / 45,
  light / 0.4, LOS across one `thinned` cell (not near an end) 0.5, clear, with `elevated` 0; `gapped`
  29 / — / 27, none / 0.2; a gone fence cell 19 / 208 / 22 (its fence neighbours block wheels, so it is a
  tight cell: 26 × 8, `vehicles.md` §9.3).
- **T-DESTR-9 (lines, crushing and breaching):** the same wall; an `mbt` from (51, 31) to (71, 31): on the first
  tick its position is in a wall cell c = (30, y), cells (30, y − 1..y + 1) gone, a `CellDamaged` each; the middle cell costs
  19 / 26 / 22, the two end cells border wall cells and cost 19 / 208 / 22 (tight for wheels). A rifle squad walking across: nothing. Over a `holed` or `rubble` cell: the same. A breach charge
  aimed at a `holed` cell: accepted (`engineers.md` §4 rule 3), the gap takes the holed cells.
- **T-DESTR-10 (forest):** G0 with forest cells x 20..44, y 20..30. `mortar_81` at (65, 51) (cell (32, 25)): P 10,
  nothing; a second: `stripped`. `cannon_120` there: 1 cell `stripped`. `howitzer_155` at (41, 51) (cell
  (20, 25)): 15 cells `stripped` (x 20..22, y 23..27; x 18..19 are not forest; the ring gets 30). `agl_40`: P 4,
  nothing. LOS cell (19, 25) → (45, 25): 1.0 (blocked); after `howitzer_155` at (65, 51): 0.9 (clear). Two
  `howitzer_155` at (65, 51): (32, 25) P 120 `felled`, the rest of its 5 × 5 `stripped` (P 60). The same two
  impacts crater all 25 cells `crater_large` (ground 45 + 45 at the centre, 22 + 22 = 44 ≥ 40 in the ring), and
  the crater combines with the forest row (§6, §7: better cover, larger concealment, multipliers multiplied):
  `felled` + `crater_large` costs round(3.0 × 1.5 × 16) = 72 / — / round(4.0 × 1.3 × 16) = 83, heavy / 0.3;
  `stripped` + `crater_large` costs round(2.2 × 1.5 × 16) = 53 / — / round(3.0 × 1.3 × 16) = 62, **heavy**
  (the crater's) / 0.3. The forest rows alone (a cell set to the state with no crater under it): `felled`
  48 / — / 64, heavy / 0.3; `stripped` 35 / — / 48, light / 0.3. An `mbt` driven through strips exactly the cells its
  position enters.
- **T-DESTR-11 (craters):** `mortar_81` at (11, 11) (cell (5, 5), open): `crater`, a man in it has cover light,
  concealment 0.2; costs 23 / 38 / 25. `howitzer_155` there: (5, 5) `crater_large` (heavy / 0.3, costs
  29 / 77 / 29) and the 24 cells within 2 `crater` (P 22). On a `road` cell: `crater_large` costs
  round(1.0 × 1.5 × 16) = 24 / 48 / round(1.0 × 1.3 × 16) = 21. A water cell, a building cell, a car cell: P
  recorded, no overlay (the car cell keeps its row). A man beside a crater (not in it) gets nothing from it.
- **T-DESTR-12 (building faces):** B0 of `buildings.md` §15 (faces 0 south y 100, 1 east x 120, 2 north y 112,
  3 west x 100; halves split at y 106; facade cells 14 in each half). `mortar_81` at (111, 107): D 8 and face 2
  (north, 5 m) 8. Three: face 2 P 24 ≥ 20 → holed, `BuildingFaceHoled` (0, 2); the man of T-BLD-2 on slot
  (55, 55) now reads cover 0.45 / 0.5 and `he_inside` 0.7 although B0 is in state 1 (D 24; the §19.2 state 2 values); a man on
  a south slot reads `garrison.cover`. `rifle_556` struck rounds at a garrisoned man: D unchanged; `hmg_127`: D +1 and his
  face +1 each.
- **T-DESTR-13 (the half that falls):** B0 with face 2 at 40 and face 0 at 20 (hook), then hook to D 84: state 3,
  `fallenHalf` high; slots = 14 south-half facade cells × 1 floor; a man whose slot was on row y 55 is reslotted
  onto a low-half cell; capacity 3 as built. With faces equal: the low half falls.
- **T-DESTR-14 (demolition):** B0 (SP 120): breach charges at its facade (`engineers.md` §6): 60 each: state 2
  after 1 (60 ≥ 48), state 4 after 2 (120 = SP; state 3 skipped, one 0.5 collapse roll). `cannon_120` HE impacts in B0: states
  1, 2, 3, 4 after 1, 3, 5, 6 (20, 60, 100, 120).
- **T-DESTR-15 (hash):** each changes the World hash on its tick and survives a snapshot round trip: a prop's P,
  a prop state, a cell's P, a face's points, `fallenHalf`. Two runs agree; `fromReplay` matches; Linux = Windows.
- **T-DESTR-16 (slice soak, reported, not a gate):** the slice AI vs AI soak (`docs/research/29-slice-battle.md`
  recipe) on the PR's main and on the PR, same seeds: win shares, median end tick, and per game the number of
  prop, cell and building state changes and craters. The lead decides on a balance follow-up.
- **T-TREE (lone trees, #617; `simcore/tests/test_destruction_trees.cpp`):** 1 data (class, column = forest column,
  the trunk row, each bad shape fails naming its path, optional class and column); 2 the `trees` array (fields,
  decimals, every bad entry, the 1,024 cap); 3 the fall direction (eight directions, sector edges, a tie and no vector
  give E); 4 impacts (points, splash, events, one event at the highest state); 5 eight directions, trunk cells and
  lengths, rows and costs; 6 stops (a wall, another trunk, the grid's edge); 7 wheels shut out on a road, men and
  tracks slowed, sight unchanged; 8 the heaviest impact of the tick decides, the first on a tie, the direction is kept;
  9 a tank fells a tree along its step and clears a trunk (four directions, snapped trunk across a corridor); wheels
  and men do not crush; 10 a wheeled squad plans again round a trunk, fails when there is no way, leaves a cell closed
  under it, a tank keeps its path; 11 the hash, the snapshot and every refusal; 12 map 01's 111 trees by kind, each on a
  clear cell, a felled avenue tree shuts the road.
- **T-DESTR-17 (map 01 state):** with `"state": "husk"` on `village_car_burnt`, map 01 loads it in state 3, no
  event, cell (260, 229) heavy / 0.2 / opacity 0.3; every other prop 0. `"state": "burning"` (has `lasts_s`) or an
  unknown id: a load error naming the entry.

## 16. Budget
**Sim** (map 01: 37 polygon props; 213 fence, 443 wall, 1,945 hedge, 31,628 forest cells; 15 buildings; `maps.md`
T-MAP-6, `props.md` §5):

| Cost | Bound |
| --- | --- |
| state | 20 props × (P, state, stateTick); faces ≤ 4–8 per building; the cell damage table holds only cells that took points (one artillery game: a few thousand entries) |
| per struck round | the cover cells already walked (≤ 3) and one cell → target lookup (static table built at load) |
| per impact | ≤ 11 × 11 cells for props; ≤ 5 × 5 cells (k ≤ 2) for lines, forest and ground; one face search |
| per crusher per tick | one cell compare and one lookup |
| cost refresh | at most twice a tick (steps 6 and 8), only in a tick with a change; it may be skipped when no changed cell's new cost is below the pathfinder's current lowest for that mobility (a higher cost cannot break the heuristic) |
| per-map caps | the validator caps a map at 256 polygon props and 8,192 line cells (§17); the cell damage table is capped at `max_cells_damaged` 65,536 entries: past it no new entry is made, so a cell not yet in the table takes no points and is not crushed (the sim has no log: `cellDamages().size()` at the cap is the read); cells already in it keep taking points. The one exception is a charge's gap (`engineers.md` §7): its cells are always entered, in the gone state, because the gap must open |

Each sim PR reports `simcli` benchmark and AI vs AI tick times before and after.

**Presentation** (`vfx.json` → `destruction`):

| Key | Value | Meaning |
| --- | --- | --- |
| `fires_live` | 12 | burning props with full flames and smoke; the rest embers |
| `debris_bodies_live` | 150 | Chaos rigid bodies alive at once; past it, sprite bursts only |
| `debris_life_s` | 6 | a body is frozen (static mesh, no physics) after this |
| `swaps_per_frame` | 32 | cosmetic swaps (trees, sections, bushes) per frame; the rest queue. **Rule swaps** (props, cells, building states and halves) are never queued: drawn the frame the state changes |
| `chips_live` | 150 | bullet-pock decals |
| `craters_live` | 2000 | crater meshes as HISM instances; past it, the oldest small craters draw as decals only |
| `shake_sources_live` | 8 | blasts shaking foliage at once |
| `foliage_shake_m`, `foliage_shake_s` | 40, 1.5 | shake radius and time |
| `tree_strip_points` | 20 | lone trees strip from impacts with `M[W].forest ≥` this; snap from twice it |
| `destruction_gpu_ms` | 1.0 | measured target for all of it on the 2080 Ti at the slice view |

**Swaps:** every state of an asset is its own static mesh with the **same pivot and forward axis** (Codex round
12 builds `shot_up`, `crushed`, `flipped` for the civilian vehicles); one HISM per (asset, state); a swap moves
the instance between HISMs with the same transform. `burning` draws the `shot_up` mesh plus fire; `husk` draws
`car_burnt`. A missing mesh falls back `flipped → husk → shot_up → parked`, `crushed → husk`; the grey box draws
the row's `height_m`. **No runtime physics on anything with a rule.**

## 17. Build order and issues
All in `M5 Slice`, by role, not `ai-ready` until the lead releases them, except those marked Post-slice.
1. **#611 (role:lead, validator):** matrix rows = `weapons.csv` ids not of kind `sam`, columns = the ten
   classes; `splash_cells` keys = `he.weapons` keys + `breach.weapon`; class keys = the `props.json` polygon
   types + `fence`, `hedge`, `wall`, `forest`, `ground`; thresholds strictly ascending; crush and `then` states
   of higher index; passability never shrinks (§3.3) against `props.json`, `features.csv`, `terrain.csv`;
   `building.face_holed_points` > 0; every building of every map has, for each half, `|facade cells outside
   that half| ≥` its state-3 capacity (§8.3); a map holds ≤ 256 polygon props and ≤ 8,192 line cells; (after
   the prop sim issue) a map entry's `state` is a state of its type without `lasts_s`.
2. **#612 (role:sim), after #611:** the loader for `destruction`; props: struck-round and impact points,
   flip, crush, timers, rows per state in the grid (a `Feature` per non-initial row is one way, appended as
   `Ruin` was), the map `state` key (+ schema + `village_car_burnt`); struck cell on `CoverHit` / `Hit`;
   `PropDamaged`; read API, hash, snapshot. T-DESTR-1–7, 15–17 (prop parts).
3. **#613 (role:sim), after #612:** cells: lines, forest, craters (§5–§7): points, splash, crush, rows,
   the `engineers.md` §1 / §7 change, the cell damage table, `CellDamaged`, refresh once per step.
   T-DESTR-8–11, 15, 16.
4. **#614 (role:sim), after #612:** buildings: the matrix as the source of building points (delete
   `structure_per_hit` and `breach.building_points` in the same PR, charge 60), struck rounds on garrisons,
   faces, holed faces, the half that falls, `BuildingFaceHoled`. T-DESTR-12–15, 16, and the T-BLD / T-ENG tests
   that pinned 30 per charge.
5. **#615 (role:unreal), after #612 / #613:** rule swaps for props, lines, forest and craters (HISM,
   shared pivots, fallback, grey-box heights, fire on `burning`, crater meshes, #450's gap cut-out for gone
   cells); debug overlay of P and states.
6. **#616 (role:unreal), after #615, #614 and #297:** building faces and sections, the fallen-half
   meshes, the badge's holed-face marks, and the cosmetic layer (§11) with the `vfx.json` caps.
7. **#617 (role:sim, moved into the slice; with the `trees` data, the matrix column and class, by lead ruling):** lone trees as
   map entries, felled trunks, road blocks, re-pathing (§10), T-TREE-1 to 12 (below). Built. The Unreal side (the
   dressing reads `trees`, trunk and tree swaps, the events) is its own issue.
8. **Post-slice #618 (role:sim):** campaign persistence of props, cells and faces in the battle file, as
   `buildings.md` §19.10.

## 18. Not yet
Fire that spreads (hedges, fields, props; buildings: `building-fire.md`, #714); burning props as sim smoke sources (`combat.md` §6);
destroying, pushing or towing military vehicle hulks (`wrecks.md` §16); engineers clearing trunks, rubble and craters;
repair; tree bursts (shells bursting in crowns); props pushed rather than crushed. Per-floor building damage, damage
where it lands and ground deformation: `destruction-v2.md` (#833).
