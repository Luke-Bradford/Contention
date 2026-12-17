# Building fire: what lights a building, how it burns, what is left (v1: #714 designed, not built)

*A building whose roof, floors or walls are timber catches fire from the high explosive that lands in it. It
burns for minutes, drives its garrison out, hides what is behind it in smoke, loses its roof and upper floor
(a barn everything above its brick base, a shed everything), may light a timber neighbour, and leaves a burnt
shell that men can fight from again once the fire is out. Numbers: `combat_rules.json` → `building_fire` (§3).
What burns comes from `data/constructions.json` (`construction.md` §8). Research, sources and the oracle:
`docs/research/49-building-fire.md`. Nothing here is built; the issues are in §17.*

**PO direction:** 2026-12-10, all scenery reacts to fire; 2026-12-15, fire must be dynamic in the engine
(both relayed by the lead on #714). Lead's brief: ignition from HE points, burn duration, floor and roof loss,
the garrison forced out, a smoke source, a burnt state; spread only if it stays simple.

Read with: `construction.md` §1 (con(b), slot and structure walls), §3.1 (`burns`), §8 (what burns, what is
left); `buildings.md` §4 (the Garrison order), §5.1 (the door step), §10 (getting out), §19 (states 0-4, D(b),
SP(b), the damage step); `destruction.md` §3.2 (the matrix), §12 (order of a tick); `destruction-v2.md` §4 (where a
hit lands), §7.1 (the storey factor); `combat.md` §6 (smoke clouds, the LOS term).

**Design aim: fire is a second way to take a building away, slower than a collapse and readable from far off.**
A barn catches from one tank round; a house from three, or eight mortar bombs. The player sees the smoke and the
flames at once and has a short time to move his men before they are driven out by the back door; a few minutes
later the roof falls in and the house is a shell. **Fun first:** no randomness (points you can count, like the
damage states), one smoke disc per fire (what you see is what blocks), times shortened to fit one phase of a
15-18 minute battle, nobody burns to death (the garrison leaves first), and fire jumps only to timber close by.
**Realism:** what burns and what is left are the real materials' (research 41 §5); barns catch far more easily
than brick houses, burn longer and leave a brick base; masonry walls stand as a shell; fire jumps between
buildings by radiation and embers over metres, not tens of metres (research §3).

---

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick, b, cells(b), D(b), SP(b), state(b), door cell | as `buildings.md` §1 and §19 |
| con(b), structure wall, slot wall | as `construction.md` §1 |
| M[W].building | the `building` column of the damage matrix (`destruction.md` §3.2), before any `points_pct` |
| fire class | `none`, `shell`, `upper` or `whole`: what of b burns (§4) |
| fire points F(b) | an integer, `0 ≤ F ≤ destruction.max_points`: the heat b has taken (§5) |
| ignited, t_i | b has caught fire, at tick t_i (§5); a building ignites at most once a battle |
| age | `tick − t_i` of an ignited building |
| stage | `none` (0) before ignition; then by age: `burning` (1), `untenable` (2), `fallen` (3), `out` (4) (§6) |
| on fire | stage 1, 2 or 3 |
| need(b, s) | the lowest D that reaches state s: `ceil(min_pct_s × SP(b) / 100)` (integers; `buildings.md` §19.3) |
| bbox(b) | the axis-aligned box of b's map polygon, metres: `xmin, xmax, ymin, ymax`; w = `xmax − xmin`, h = `ymax − ymin` |
| gap(b, o) | the shortest distance in metres between the polygons of b and o: the minimum over every vertex of one and every edge of the other, both ways (point-to-segment). Static, computed at load; compared squared |
| "N s" | `round(N × 20)` ticks |

## 2. What changes
| | Today (built) | With this design |
| --- | --- | --- |
| HE in a building | adds P to D(b), a face, a section or roof cell, a storey | the same, and **M[W].building to F(b)** (§5) |
| Fire | burning props only (`destruction.md` §4), picture only | a building with timber in it catches at a fire-points threshold and burns through four stages (§6) |
| A garrison | leaves when ordered, broken, or ruined out | also **driven out** by fire: no entry while it burns, out by the back door when it becomes untenable (§7) |
| Damage | only hits raise D(b) | the **fall** raises D(b) to the class's burnt state (2, 3 or 4) (§8) |
| Smoke | grenades, dischargers, mortar shells | plus **one fire cloud per burning building** (§9) |
| Spread | none | at the fall, timber buildings within 12 m and masonry ones within 4 m catch (§10) |

Unchanged: the matrix, D(b) from hits, the states and their rows, faces, sections, roof cells, storeys, ruins,
props, lines, woods, trees, the cloud shape and the LOS term (the smoke cap and the weather multiplier skip fire
clouds, §9). No new RNG draw (the fall's collapse roll draws as built, only for a man still inside, §7).

## 3. Data: `combat_rules.json` → `building_fire`
A new top-level block. Unknown top-level blocks are ignored by the sim's loader and `contentHash` hashes only what
it parses, so the block is inert until the sim reads it; it is added on the data branch
`feature/714-building-fire-data` (block and schema) and brought in by the sim issue (§17), after the lead's
validator issue. In the file it sits **before** `destruction`, beside `blast_dust` (`simcore/tests/test_destruction_trees.cpp`
edits the `destruction` block by its text: keep new keys out of it). Tables without the
block, or without `constructions.json`, play exactly as today (T-FIRE-1).

```json
"building_fire": {
  "doc": "docs/design/building-fire.md (#714)",
  "classes": {
    "shell": {"ignite_points": 60, "untenable_s": 30, "fall_s": 240, "burn_s": 480, "burnt_state": 2, "spread_m": 4},
    "upper": {"ignite_points": 20, "untenable_s": 10, "fall_s": 120, "burn_s": 600, "burnt_state": 2, "spread_m": 12},
    "whole": {"ignite_points": 16, "untenable_s": 10, "fall_s": 60,  "burn_s": 240, "burnt_state": 4, "spread_m": 12}
  },
  "smoke": {"margin_m": 6, "build_s": 30, "fade_s": 60}
}
```

| Key | Meaning | § |
| --- | --- | --- |
| `classes.<c>.ignite_points` | F(b) at or above which a building of class c catches (integer ≥ 1) | §5 |
| `untenable_s`, `fall_s`, `burn_s` | the ages at which stages 2, 3 and 4 begin, seconds (integers; `0 < untenable_s < fall_s < burn_s`) | §6 |
| `burnt_state` | the `building_damage` state the fall raises b to (2, 3 or 4) | §8 |
| `spread_m` | a building **of this class** catches when a building within this gap falls (metres, ≥ 0) | §10 |
| `smoke.margin_m` | the fire cloud reaches this far beyond the building (even, ≥ 0) | §9 |
| `smoke.build_s`, `fade_s` | the cloud grows over `build_s` and fades over its last `fade_s` (each ≤ every class's `burn_s`; `build_s + fade_s ≤` every `burn_s`) | §9 |

`classes` has exactly the three keys `shell`, `upper`, `whole` (class `none` has no row: it never burns).
**Checks.** The schema rejects bad shapes (a missing or extra class, an unknown key, `ignite_points` < 1,
`burnt_state` outside 2..4, an odd `margin_m`, a non-integer time). The sim's loader also rejects, naming the
path: `untenable_s ≥ fall_s`, `fall_s ≥ burn_s`, and `build_s + fade_s >` a class's `burn_s`. The validator (lead
issue, §17) adds the cross-block checks: `fall_s − untenable_s ≥ garrison.max_capacity ×
garrison.door_interval_s` (24 × 0.5 = 12 s: a full garrison is out before the fall, §7); `burnt_state` is a
`building_damage.states` index; `ignite_points ≤ destruction.max_points` (F is capped there).

**Why these numbers** (research §2-§3; the slice soak in §14):

| Class (map 01) | Catches from | Unsafe after | Roof falls at | Smoke until | Left |
| --- | --- | --- | --- | --- | --- |
| `whole` (farm_shed) | 1 tank round, 2 mortar bombs | 10 s | 1 min | 4 min | nothing above the 0.6 m base: a ruin |
| `upper` (the barns) | 1 tank round, 3 mortar bombs | 10 s | 2 min | 10 min | the 2.5 m brick base all round: state 2 |
| `shell` (houses, church, workshop, cottage) | 3 tank rounds, 8 mortar bombs | 30 s | 4 min | 8 min | the masonry shell: state 2 |

Real times are tens of minutes to hours (a room reaches flashover in minutes, a timber floor falls at 7-19 min
in a furnace, a hay barn smoulders for hours, research §2); **fun first**, each fire is one phase of the battle.

## 4. Fire class from the construction
Derived at load from con(b) and `constructions.json` (`construction.md` §3), in this order, the first that holds:

| Class | When | Map 01 |
| --- | --- | --- |
| `whole` | the structure of b's **structure wall** burns (`materials[walls[sw].structure].burns`, sw = `wallAt(b, aim_height_m)`) | farm_shed (boards from 0.6 m: the 1.0 m aim height reads boards) |
| `upper` | b has `upper_walls` and their structure burns | farm_barn, village_barn, field_barn_e, field_barn_n |
| `shell` | the structure of b's `roof` burns, or b has `floors` and their structure burns | the six houses, the cottage, the church, the workshop |
| `none` | otherwise | village_shop (`felt_on_slab`, `rc_slab`: only the felt and the contents burn; the building stands) |

Without `constructions.json` fire is off (§15). The covering of a roof (felt, tiles) and the skin of a wall (tar
coat) never decide the class: a felt roof on a slab does not bring the slab down. The full map 01 table, with each
fire cloud, is research §5.

**What the loader reads in addition** (today it reads `aim_height_m`, the walls' `sim` and the walls of each
construction): every material's `burns`; the `structure` of every wall, roof and floor record; and each
building's resolved `roof` and `floors` (the map key, else `defaults[kind]`). Load errors, naming the building
and key as built: a `roof` or `floors` id that is not a record of that kind; a record's `structure` that is not a
material. (Every material has `burns` and every construction has `roof` by the schema.)

## 5. Ignition
**Fire points (step 5).** Every impact of group `blast` (`construction.md` §1: an HE impact that is not the
breach charge; indirect and direct HE alike) whose cell(I) is a cell of b, with `state(b) < 4`, adds
`M[W].building` to F(b) (capped at `destruction.max_points`). That is the same set of impacts that adds P to D(b)
(`buildings.md` §19.3, `destruction-v2.md` §4), counted **without** the wall's `points_pct`: fire is about what
burns inside, not how strong the wall is. Nothing else adds fire points: struck rounds (bullets, rockets,
missiles), the breach charge, the ram and grenades add 0 (v1: §18). Splash adds nothing. `agl_40` (matrix 0) adds 0.

**Ignition (the fire step, §11).** A building b with class ≠ `none`, not ignited, `state(b) < 4` and
`F(b) ≥ classes[class(b)].ignite_points` **ignites** on this tick: `t_i = tick`, cause `hit`. Then, the same tick:
- event `BuildingFire` (b, stage 1, cause);
- its fire cloud is added (§9);
- every squad `Approaching` b: `OrderDropped` (squad, Garrison), state `None`, the squad halts (takes cover,
  `formations.md` §11.2 rule 2), as `buildings.md` §19.6 does for a ruin;
- every squad `Entering` b: its men outside stop walking to D and hold where they are (goal = their position,
  as at the start of an exit, `buildings.md` §10.1); they join the drive-out of stage 2 (§7).

A building ignites once per battle. F(b) keeps counting after ignition and after the fire is out (it changes
nothing then; it is state for the presentation and the debug overlay).

**Hits to ignite on map 01** (`ceil(ignite_points / M[W].building)`):

| W (M[W].building) | `shell` (60) | `upper` (20) | `whole` (16) |
| --- | --- | --- | --- |
| `cannon_105/120/125` HE (20) | 3 | 1 | 1 |
| `mortar_81` (8) | 8 | 3 | 2 |
| `mortar_120`, `mortar_120_guided` (24) | 3 | 1 | 1 |
| `howitzer_152/155` (45) | 2 | 1 | 1 |
| `rocket_122` (40) | 2 | 1 | 1 |
| `agl_40` (0), `breach_charge` (group `charge`) | never | never | never |

## 6. Burning: four stages
`stage(b, t)` is derived for the whole of tick t from the age `t − t_i` and the class's row (0 before
ignition). Every rule that asks for the stage (rule 2b in step 1, the door step, the read API) reads it this way,
so a building reaches stage 4 at the start of the tick `t_i + burn_s` and a `Garrison` sent on that tick is
accepted. The fire step (§11) only emits the events and runs the actions of a stage on the tick its age is reached
(age exactly `untenable_s`, `fall_s`, `burn_s`).

| Stage | Age | What it is | Rules |
| --- | --- | --- | --- |
| 1 `burning` | 0 to `untenable_s` | smoke from the roof and windows, the first flames | nobody may enter (§7); the men inside stay, in the smoke (§9) |
| 2 `untenable` | from `untenable_s` | flames at the windows, rooms full of smoke | every squad inside is driven out (§7) |
| 3 `fallen` | from `fall_s` | the roof and upper floor fall in, sparks and embers | D(b) rises to the burnt state (§8); neighbours may catch (§10) |
| 4 `out` | from `burn_s` | smouldering, no flame | the fire cloud is removed the next tick (§9); b may be garrisoned again (§7); new HE never lights it again |

Stages never go back. A building ruined (state 4) while on fire keeps its stages and its cloud to the end, and
still spreads at its fall (§10): the rubble burns.

## 7. The garrison
**No entry while on fire (stages 1-3).** Changes `buildings.md` §4 and §5.1:
- `Garrison` gains rule **2b**, after rule 2: b is on fire → `OrderDropped` (squad, Garrison).
- The door step lets no one into a building on fire: an `Entering` squad's stragglers do not enter (they hold
  where they are from ignition, §5; at stage 2 they are part of the exit, below).
- `Approaching` squads were dropped at ignition (§5).
- The first-entry check (`buildings.md` §5.2) gains refusal **3**: b is on fire → `OrderDropped` (squad,
  Garrison), state `None`, the squad halts.
- A stored `Garrison` (`buildings.md` §10.2): when the last man is out and the stored order's building is on
  fire, the squad gets `OrderDropped` (squad, Garrison) and halts instead of starting the approach (as for a
  ruined target). These two close the one path round rule 2b: a squad leaving building A with a `Garrison` on b
  stored before b caught.

**Driven out (stage 2).** On the tick b reaches stage 2, every squad whose garrison building is b and whose state
is `Entering` or `Garrisoned`, in squad index order, **starts an exit** (`buildings.md` §10.1) with:
- stored order `Stop` (once the last man is out the squad halts and takes cover, as built);
- exit door X = the door cell of b **farthest from its Qc** (largest squared cell distance; ties: lower y, then
  lower x): the back door, away from the threat it was facing.

This is not a command: no broken filter, no `OrderDropped`; a broken garrison with no fall-back (`buildings.md`
§9) is driven out the same way. `Exiting` squads keep their exit. Men inside wait their turn at the door as
built (`buildings.md` §10.3): a 9-man squad is out in 4 s. A player who moves his men before stage 2 chooses his
own door (the toast and the countdown of §12 tell him).

**Blind in the smoke.** From ignition the fire cloud (§9) grows over the building's own cells: once it reaches
his cell (village_house_1: the long walls after 8 s, the gables after 19 s), a man inside sees one cell out at most and nobody outside sees him
(`combat.md` §6.6: half a cell at each end, 0.5 per cell). This is intended: the rooms are filling with smoke;
the garrison is out of the fight before it is driven out, and safe from aimed fire while it leaves.

**After the fire (stage 4):** `Garrison` is accepted as built: b is now at least in its burnt state (a shell,
ground floor only; a barn's brick base, its ground floor) and can be held again; a ruin (the shed) is refused as
built.

**Nobody burns.** Fire deals no damage and no suppression to men in v1. The validator keeps `fall_s −
untenable_s` above the time a full garrison takes to leave (§3), so no one is inside at the fall in practice; if
someone is (a squad that could not get out), the damage step's collapse roll for the new state applies to him as
built, credited to `lastDamager(b)` if HE hit b this tick, else to no one (`Kill` from `kNoSoldier`, no weapon).

## 8. What the fire takes: the fall (stage 3)
On the tick b reaches stage 3: `D(b) = max(D(b), need(b, burnt_state))`, with no face, section, roof or storey
points and no lastDamager. The building damage step that follows in the same tick (§11) moves state(b) as built
(`buildings.md` §19.5): `BuildingDamaged`, the collapse roll (nobody inside), floors lost and the reslot, the
half that falls at state 3 (`destruction.md` §8.3: the half with more face points; a tie, the low half), the ruin
at state 4 with its cells (§19.6) and spill (`destruction-v2.md` §9.2). A building already at or past its burnt
state does not change.

| Class | Burnt state | What it means in the rules | What is drawn (`construction.md` §8.1, materials' `burnt`) |
| --- | --- | --- | --- |
| `shell` | 2 `structural` | ground floor only (the church keeps two), state 2's cover row and `he_inside` | the walls stand black above every window; roof and floors fallen in; the church tower stands |
| `upper` | 2 `structural` | ground floor only, the full room, state 2's row: the brick base stands all round (state 3 would drop a half) | the brick base, charred stubs, steel sheets slumped on the ash |
| `whole` | 4 `ruined` | ruin cells (heavy cover, walkable), spill at the doors | a black patch, a few posts |

**Roofs after the fall.** `destruction-v2.md` §7.1's `base` reads a roof cell of a fallen building (stage ≥ 3) as
not intact: the first bomb on a burnt single-storey shell bursts inside (× 1, not × 0.5). Derived from the stage;
no roof cell changes state and no `RoofDamaged` is emitted.

**The presentation contract** (`destruction-v2.md` §11): `roofState`, `sectionFallen` and `buildingRevision` do not
change for a fire, except through the fall's `BuildingDamaged` (as any state change). Unreal draws the fire from
`buildingFireStage` and the `BuildingFire` events on top of the sections; from stage 3 it draws every roof cell of
the building as gone, whatever `roofState` says (later roof hits still emit `RoofDamaged`, for the marks).

**Why the raise and not a new state.** A burnt house plays exactly like a house that lost its roof and upper floor
to shells, because that is what it is; one set of rows, one presentation contract (`BuildingDamaged`), and the
campaign keeps it through D(b) (`buildings.md` §19.10) with no new persistence.

## 9. Smoke: one fire cloud per burning building
On ignition, one cloud of the built list (`combat.md` §6.2) with a new source **`Fire`** (appended to
`SmokeSource`, the next free value; `weather.md` §5.1 appends `Dust` too, whichever is built first takes the lower
value):

| Field | Value |
| --- | --- |
| centre | the cell of bbox(b)'s centre: `(floor((xmin + xmax) / 4), floor((ymin + ymax) / 4))` |
| `rc` | `ceil(max(w, h) / 4) + margin_m / 2` cells: half the longer side, in cells, plus the margin |
| `startTick` | `t_i + 1` |
| `buildTicks`, `fadeTicks` | `smoke.build_s`, `smoke.fade_s` |
| `lifeTicks` | the class's `burn_s` |

Its radius and density follow `combat.md` §6.2 as built: it grows a cell at a time over 30 s to the full disc,
holds density 1 and fades over the last minute; it is removed in step 1b of the first tick with age ≥ `lifeTicks`
(one tick after stage 4 begins). It counts in `smoke(c)` like every smoke cloud: it blocks sight (`combat.md` §6.6), blinds
observers, and is not cover.

**The cap.** `smoke.max_clouds` counts and removes only `Grenade`, `Discharger` and `Shell` clouds: a new one of
those removes the lowest-id cloud of those three sources when they already number `max_clouds`; a fire cloud
neither counts nor is ever removed by the cap (there is at most one per building), and a dust cloud keeps its own
cap (`weather.md` §5.1). The weather's `smoke_life_mult` (`weather.md` §4.3, #938) does not apply to
fire clouds: a fire burns as long as its fuel.

**Map 01:** village_house_1 centre (244, 233), rc 8: a disc 34 m across (x 472-506, y 450-484), 197 cells, 6-8 m
past the gables and 12-14 m past the long walls; farm_barn rc 10 (317 cells): a burning barn hides the farmyard
from the field. Every building's centre and rc:
research §5.

**Fun first:** real smoke rises in a column and drifts downwind; ours lies round the building as a disc, so
the player can see exactly what it hides, and both sides are blind through it.

## 10. Spread
On the tick b reaches stage 3 (the roof falls in, embers fly), after its raise: every other building o, in index
order, with class ≠ `none`, not yet ignited, `state(o) < 4` and `gap(b, o)² ≤ classes[class(o)].spread_m²`
**ignites** on this tick (§5's list, cause = b). Its stages count from this tick; it can spread in turn at its own
fall. The receiving building's class decides: boards and hay catch from 12 m (radiation from a fully involved
neighbour plus embers), a masonry shell only from 4 m (eaves almost touching). `spread_m` 0 turns spread off for
that class. The neighbour lists are static (computed at load from the map polygons, `Scalar` maths), and one-way:
`fireNeighbours(b)` = every o ≠ b with class(o) ≠ `none` and `gap(b, o)² ≤ spread_m[class(o)]²`, in index order.

**Map 01** (research §5): the only pair inside the distances is village_house_5 → village_barn (gap 11.40 m ≤ 12):
when house 5's roof falls, the barn behind it catches. Not the other way (11.40 > 4). Every other gap is 14 m or
more. Spread matters more on denser maps (a farm with a barn beside the house, a street of timber sheds).

## 11. Order of a tick, state, events, read API, hash
**Tick** (adds to `destruction.md` §12 and `destruction-v2.md` §12):
1. Commands: `Garrison` rule 2b (§7).
1b. Smoke: fire clouds are removed with the others (§9).
5. Impacts add fire points (§5), with the D(b) points.
6. Apply; then **the fire step**, before the building damage step: for each building b in index order:
   a. ignition (§5) if not ignited;
   b. if `t_i < tick`: the stage whose age (`untenable_s`, `fall_s` or `burn_s`) is reached exactly this tick, if
      any: stage 2 → its event, the drive-out (§7); stage 3 → its event, the raise (§8), then spread (§10: a
      building ignited here gets its stage-1 event, cloud, dropped approaches and held stragglers now, with
      `t_i` = this tick, so step b skips it this tick); stage 4 → its event only.
   Then the building damage step and the rest of the destruction step as built (so the raise's state change, its
   events and its reslot happen this tick).
8. Movement; the door step admits no one into a building on fire (§7); exits run as built.

**State** (in `World::stateHash()` and the snapshot round trip), per building: `F(b)` (i32), `t_i` (i32, −1 =
not ignited), `cause` (i32: −1 hit, else the building index it spread from). Stage, the fallen roof and "on
fire" are derived from `t_i` and the tick. Static, derived at load: each building's fire class, cloud centre and
rc, and neighbour list. All of it is kept, hashed and joins `DataTables::contentHash()` (the block and the
derived classes) **only when fire is on** (the block and `constructions.json`, §15). **RNG:** no new draw.

**Events** (output only): `BuildingFire` (b, stage 1-4, cause; cause only on stage 1). Built events keep their
meaning: the fall's `BuildingDamaged`; the drive-out's `GarrisonExited` when the last man is out; the dropped
approach's `OrderDropped`.

**Read API:** `buildingFireClass(b)` (0 none, 1 shell, 2 upper, 3 whole); `buildingFirePoints(b)` (F);
`buildingFireIgnitePoints(b)` (the class's threshold, 0 for none); `buildingFireStage(b)` (0-4);
`buildingFireTick(b)` (t_i, −1); `buildingFireCause(b)`; `buildingOnFire(b)`; `fireNeighbours(b)` (the static
list). `smokeClouds()` lists the fire cloud with source `Fire`.

**Reference hashes:** the per-building fire state is hashed whenever fire is on (every shipped `--data` run), so every
`--data` hash moves once; runs where HE lands in timber buildings also play differently (map 01 battle, AI vs AI,
the slice). The lead re-records them (`docs/determinism-runs.md`).

**Cost:** one integer add per impact on a building; the fire step is a loop over buildings (15 on map 01) with
work only on the ticks a stage begins; spread reads a static list; one cloud per fire, ≤ 377 cells each on map 01
(the church, rc 11).

## 12. What the player sees
**HUD** (adds to `hud.md`, `buildings.md` §19.11): the building badge shows a **flame** on a building on fire
that the player can see (fire is seen by both sides, like smoke) and on an own garrison's building a countdown
to stage 2 (`OUT IN 20 s`); toasts `village_house_1 is on fire` (yellow, own garrison inside or a building in
view) and `Rifle Squad 2 driven out by fire` (red) at stage 2; the Garrison cursor on a building on fire reads
`ON FIRE` in red; the debug overlay shows `F / ignite_points` and the stage.

**Unreal** (golden rule 3: drawn from the sim's events and reads, nothing read back): per stage, smoke from the
roof and the windows (1), flames at the windows (2), the roof falling in with a burst of sparks, flames through
the roof (3), smouldering black (4); a dark smoke column rising from the cloud's centre and, at ground level, a
smoke volume over exactly the cloud's cells (as the built smoke volumes, `combat.md` §6.13, darker); light from
the flames on the ground (as the burning wrecks of #907, #956); the burnt look of each material from
`constructions.json` (`burnt`) from stage 3 on. The ground-level smoke the player can see through must be the
sim's disc; the column above it may be drawn freely (it hides nothing the sim does not).

## 13. Worked examples (map 01)
1. **A tank round into the village barn** (b 12, `upper`, SP 96, states at 15 / 39 / 68 / 96). `cannon_120` HE
   lands in it: D + 25 (`brick_250`, 125 %), F + 20 ≥ 20: it **ignites** that tick. Its cloud (centre (281, 270),
   rc 6) grows to a disc 26 m across in 30 s. At 10 s an EDP team inside is driven out by the door farthest from
   its threat. At 2 min the roof falls: D 25 → need(12, 2) = `ceil(40 × 96 / 100)` = 39 (state 2: the loft is
   gone, the brick base stands, the state-2 row). At 10 min the smoke is gone and the barn's brick base can be held
   again: one floor, capacity `floor(24 × 4 × 1 × 100 / (100 × 24))` = 4, 16 slots.
2. **Mortars on a held house** (village_house_1, b 3, `shell`, SP 144, states at 22 / 58 / 101 / 144). Eight
   `mortar_81` bombs land on it: F 64 ≥ 60 on the eighth, and D 64 (state 2 already, at 58). It ignites. At 30 s
   the garrison is driven out of the back door (the threat is east, the back door is on the west side). At 4 min
   the fall raises D to need(3, 2) = 58: no change (D is 64). The smoke disc (rc 8, 34 m) hides the house and the
   road beside it for 8 minutes.
3. **The church** (b 5, `shell`, SP 378). Its 60 cm walls give tank HE 12 points (`brick_600`), so 13 rounds
   take it to `structural`; but its timber roof catches at F 60: three tank rounds or eight bombs. Four minutes
   later the roof falls: D rises to need(5, 2) = 152, state 2: the belfry storey is gone (two floors left, as
   `buildings.md` §19.4), the walls stand. **Choice, flagged for the lead:** fire is the cheaper way to take the
   church's view away, and its garrison is out for seven and a half minutes (from 30 s to 8 min); the walls still
   stop the HMG, and it is a strong
   position again once the fire is out.
4. **The shed** (b 2, `whole`, SP 48). Two bombs (F 16): it ignites; 10 s later out; at 1 min D → 48, ruined: a
   black patch of ruin cells. Its smoke lasts 4 min.
5. **Spread.** village_house_5 (b 9) catches; at its fall (4 min) village_barn (b 12, 11.4 m away) catches; the
   barn's own fall at 6 min lights nothing (house 5 is a shell: 11.4 m > 4; the workshop is 18.4 m away).

## 14. Measured: the slice
Slice AI vs AI soak (`scenario_slice.json`, seeds 1-1,800, 36,000-tick cap) on `main` at 88bf47e, against a
scratch build of the same commit with §5, §6, §8's raise, §9's cloud and §10 (the shipped numbers of §3).
"main" is that build with the fire switched off (no fire code runs). Shares are of decided games (no draws).

| Run (seeds 1-1,800) | ADC wins | EDP wins | ADC share | median end |
| --- | --- | --- | --- | --- |
| main | 891 | 909 | 49.5 % | 15.9 min |
| fire | 893 | 907 | 49.6 % | 15.9 min |

- **How often:** 337 of the 1,800 games (18.7 %) have a fire: 299 one, 37 two, 1 three; 376 fires in all. By
  building: farm_barn 162, village_barn 70 (5 of them by spread from village_house_5), farm_shed 55, village_church
  34, village_workshop 19, field_barn_n 18, village_house_2 12, village_house_5 5, village_house_3 1; the other
  houses, the cottage and field_barn_e never. Barns and the shed are 305 of the 376 fires (81 %), as designed: timber
  catches, brick does not.
- **When:** median ignition at 10.4 min (quartiles 8.6 and 11.9 min): fires come with the second half of the
  battle, when the mortars and tanks are on the farm and the village.
- **What changes:** exactly the 337 games with a fire play differently (World hash); 26 end ticks change and **2
  winners** (both to ADC). In the games with a fire ADC wins 129 of 337 (127 without fire on the same seeds).
  **No balance shift; no value needs to move.**
- **Not measured:** the drive-out of §7 (no AI squad garrisons a building in AI vs AI, `slice.md`: 0 squads were
  inside a building at its stage 2), the roof rule of §8 and the cap rule of §9 (the prototype's cloud bypassed the
  cap; whether any game reached 128 clouds was not checked). The player's side of fire (a garrison driven out, the church's
  view lost) is a playtest question, not a soak one. #1036 measures it again on its own build (T-FIRE-12).

## 15. Edge cases
| Case | Rule |
| --- | --- |
| No `building_fire` block, or no `constructions.json` | fire is off: no F, no fire state, nothing hashed; play and hashes exactly as today. Fire is on only with both |
| A building of class `none` | F counts, never ignites |
| Two impacts in one tick take F over the threshold | one ignition (the fire step runs once) |
| An impact ruins b (state 4) on the tick F crosses the threshold | the fire step runs before the damage step, with state(b) < 4 still: b ignites, then is ruined; the rubble burns its stages (§6) |
| A building ruined before it ignites | never ignites (no fire points to a ruin, `state(b) < 4` check) |
| A building ruined while on fire | stages and cloud run on; the raise and the drive-out find nothing to do; it still spreads at its fall |
| A building whose fire is out (stage 4) takes more HE | F counts on; it never ignites again |
| A squad leaving another building with a `Garrison` on b stored, b catches meanwhile | at its last man out: `OrderDropped`, halt (§7) |
| HE takes b past its burnt state before the fall | the raise changes nothing |
| A building loaded damaged from a battle file | F 0, not ignited, as any building; fire state is not saved between battles (a building burning at the end is kept at its D; v1) |
| A squad `Exiting` b at stage 2 | keeps its own exit and door |
| A squad given `Garrison` on b while it is on fire | dropped (rule 2b); at stage 4, accepted as built |
| A squad whose leader is inside and broken at stage 2 | driven out like the others (no broken filter) |
| A squad with men inside after the fall (could not get out) | the damage step's collapse roll and drop as built; `Kill` with no firer |
| Spread to a building that is already ignited, ruined or `none` | nothing |
| Two buildings fall on the same tick and both would light o | o ignites once (index order: the first), cause the lower index |
| The smoke cap is full of grenade clouds | a fire cloud still goes in, and stays; the next grenade cloud removes the oldest non-fire cloud |
| A fire cloud's disc runs off the map | cells off the map are ignored, as built |
| Campaign | v1: fire state resets between battles; the burnt state persists through D(b) (`buildings.md` §19.10) |

## 16. Tests the sim must pass (T-FIRE)
B0 of `buildings.md` §15 (cells x 50..59, y 50..55; 2 storeys; §15's test values: SP 120, states at 18 / 48 / 84
/ 120) with a copy of this PR's `building_fire` block and `constructions.json`, and B0 given the `construction`
named in each test (`"house"`, `"barn"`, `"shed"`, `"shop"` = that kind's `defaults` entry). Impacts by the T-HE
hook. The sim lane adds a test-only "hook F": add F points to b in step 5 (same code as an impact's fire points).
Ticks ± 2 where men walk (as T-BLD); stage ticks are exact.
- **T-FIRE-1 (data):** the block loads; the sim's loader fails naming the path for: a class key other than the
  three, a missing class, `ignite_points` 0, `untenable_s ≥ fall_s`, `fall_s ≥ burn_s`, `burnt_state` 1 or 5,
  `margin_m` odd, `build_s + fade_s >` a class's `burn_s`, an unknown key (`fall_s − untenable_s` under 12 s is the
  validator's, §3). Without the block, and with the block but without `constructions.json` (fire off, §15):
  T-BLD-13's and T-DV2-4's runs give the World hash they give today.
- **T-FIRE-2 (classes):** B0 as `house` → `shell`; `barn` → `upper`; `shed` → `whole`; `shop` → `none`;
  `{"walls": "block_200", "roof": "fibre_cement_on_timber"}` → `shell`; `{"walls": "brick_380", "roof":
  "felt_on_slab"}` → `none`; `{"walls": "brick_250", "upper_walls": "boards_on_frame", "upper_from_m": 1.0, "roof":
  "felt_on_slab"}` → `whole` (1.0 ≥ 1.0: the structure wall is boards). Map 01: research §5's class column. A map
  `construction` with `"roof": "brick_380"` fails to load, naming the building and `roof`.
- **T-FIRE-3 (fire points):** each case on a fresh B0. `house`: `mortar_81` at (111, 107): F after 7 = 56, not
  ignited; the 8th: F 64, `BuildingFire` (0, 1, hit) on that tick, `buildingFireTick` = that tick. `house`,
  `cannon_120` at (111, 107) (direct): F +20 each, ignites on the 3rd. `house`: 100 `agl_40` impacts, a breach
  charge, an impact at (111, 117) (outside), 5 `at_rocket` struck rounds on a garrisoned man (D 40): F stays 0.
  `barn`: one `cannon_120` → D 25, F 20, ignites. `shop`: 10 `mortar_81` → F 80 (D 80, state 2), never ignites.
  `house` ruined first (hook P 120): later impacts add no F and it never ignites.
- **T-FIRE-4 (stages and the fall):** each on a fresh, empty B0. `house`, hook F 60 on tick 100 → t_i 100.
  `BuildingFire` stage 2 on tick 700, stage 3 on 4,900, stage 4 on 9,700 (one event each, no second stage 1); on
  4,900 D 0 → 48, `BuildingDamaged` (0, 2) the same tick, `buildingFloors` 1, capacity 6; `buildingFireStage` is 3 on
  ticks 4,900-9,699 and 4 from 9,700. `barn`, hook F 20 on tick 100: stages 2 / 3 / 4 at 300 / 2,500 / 12,100; D →
  48, state 2, no half fallen. `shed` (height 3.5 for this test: one storey, SP 60), hook F 16 on tick 100: stage 3
  at 1,300, D → 60, ruined, its cells ruin cells; stage 4 at 4,900. `house` at D 90 (state 3) before ignition: the
  fall changes nothing. After stage 4, 20 more `mortar_81` impacts: F counts, no new `BuildingFire`.
- **T-FIRE-5 (garrison):** B0 `house`; the hooks at tick t0 below are hook F 60.
  (a) T-BLD-2's **one-man** squad (enters on tick 224 at slot (55, 55) floor 1, Qc (55, 98)); t0 = 300: at tick 900
  his squad is `Exiting` with exit door **(50, 49)** (the door cell farthest from (55, 98): squared distance 25 +
  2,401 = 2,426; next (59, 49) 2,417); he is out at (101, 99) on tick 900, `GarrisonExited` on 900, the squad halts.
  (b) A second one-man squad, outside at (111, 79): `Garrison` on B0 on tick 301 and on 5,100: `OrderDropped`
  (rule 2b); on 9,900: accepted (B0 state 2, capacity 6).
  (c) A squad `Approaching` B0 on t0: `OrderDropped` on t0, it halts.
  (d) A 4-man squad `Entering` with 2 men in on t0: its 2 outside stop where they are and never enter; on t0 + 600
  it exits with the 2 inside (out on t0 + 600 and t0 + 610).
  (e) A 4-man squad `Garrisoned` in B2 of T-FIRE-7 is given `Garrison` on B0 on t0 − 5: its men come out of B2 on
  t0 − 5, t0 + 5, t0 + 15, t0 + 25; on t0 + 25 `OrderDropped` (squad, Garrison) and it halts by B2 (stored
  Garrison on a building on fire, §7).
  (f) A broken garrison with no fall-back (`buildings.md` §9): driven out on t0 + 600 like (a).
- **T-FIRE-6 (smoke):** the T-FIRE-4 house: one cloud, source `Fire`, centre (55, 53), rc 8 (`ceil(20 / 4) + 3`),
  `startTick` 101, `buildTicks` 600, `lifeTicks` 9,600, `fadeTicks` 1,200. `smokeDensity((55, 60))` (dy 7: covered
  once r ≥ 7, i.e. age ≥ 524) is 0 on tick 624 and 1 on tick 625; at full radius (tick 700) 197 cells have
  density 1. A ray from (101, 119) to (121, 119) (cells (50..60, 59), no building, dy 6): clear before tick 550
  (r < 6), opacity 0.5 on ticks 550-624 (r 6: the one cell (55, 59)), blocked from 625 (r 7: cells 52..58, opacity
  3.5). On tick 9,701 the cloud is gone. Cap (`max_clouds` 128): after ignition, 128 grenade clouds are made and
  none is removed (129 clouds listed); the 129th grenade cloud removes the first grenade cloud and the fire cloud
  stays.
- **T-FIRE-7 (spread):** B0 `barn`; B1 = `[[124,100],[134,100],[134,108],[124,108]]` height 3.5 `shed` (gap 4);
  B2 = `[[100,118],[110,118],[110,126],[100,126]]` height 7 `house` (gap 6). Hook F 20 on B0 at tick 100: on tick
  2,500 (B0's fall) B1 ignites (`BuildingFire` (1, 1, cause 0)), B2 does not (6 > 4). With B2 at y 116-124 (gap 4):
  B2 ignites too. B1 at `[[132,102],[142,102],[142,110],[132,110]]`: gap 12 point to edge ((132, 102) to B0's east
  edge), 12.17 vertex to vertex: ignites (a vertex-only distance would refuse it); at x 133-143, y 100-108 (gap 13):
  does not. B1 ruined before tick 2,500 (hook P to its SP): not ignited. B1's own fall on tick 3,700 lights nothing
  (B0 is ignited already; B2 is 16.1 m away or more). `fireNeighbours(0)` = {1} in the first layout.
- **T-FIRE-8 (roof after the fall):** B3 = B0's polygon at height 3.5 (one storey), `house`. Control: B3 at D 48 by
  hook P (state 2, not burnt), a man garrisoned, one `mortar_81` on an intact roof cell over him: storey factor base
  0.5 (`destruction-v2.md` §7.1). Burnt: B3 ignited by hook F 60, after stage 4 the same man garrisoned again, the
  same impact on an intact roof cell: base 1. His hit rates over 20,000 trials: burnt = 2 × control ± 0.02.
- **T-FIRE-9 (same tick):** B0 `house` at F 56 (hook): one `howitzer_155` impact at (111, 107) → F 101, D 45 → in
  step 6 the fire step ignites B0 (stage 1), then the damage step takes it to state 1; both events on that tick,
  `BuildingFire` first. B0 `shed` with hook P 119 and hook F 15 on earlier ticks, then one `cannon_120`: F 35 ignites
  and D 120 ruins on the same tick; the cloud runs its 240 s, stages 2-4 are still emitted, and at its fall it would
  spread (§10).
- **T-FIRE-10 (determinism):** F, t_i and cause are in `stateHash()` and the snapshot (a save mid-fire reloads to
  the same stage ticks and cloud); `fromReplay` matches; Linux = Windows; changing one `burn_s` changes
  `contentHash()`.
- **T-FIRE-11 (map 01):** classes, cloud centres and rc of research §5; `fireNeighbours(9)` = {12} and every other
  list empty.
- **T-FIRE-12 (slice soak, reported, not a gate):** §14's table on the PR's main and the PR, seeds 1-1,800: win
  shares, median end, games with a fire, fires by building, spreads, garrisons driven out.

Tests that change: none of today's (without a fire no rule changes); runs with HE on timber buildings move
(reference hashes, §11).

## 17. Build order and issues
All in `M5 Slice` (PO 2026-12-15: fire must be dynamic in the engine). Data: branch
`feature/714-building-fire-data` (the `building_fire` block before `destruction`, and its schema
`$defs/fireClass`), inert on `main` until the sim reads it; brought in by #1036.
1. **#1034 (role:lead, validator), first:** the cross-block checks of §3 (`fall_s − untenable_s ≥ max_capacity ×
   door_interval_s`, `burnt_state` a states index, `ignite_points ≤ max_points`, the time orders, `build_s + fade_s`),
   with failing fixtures.
2. **#1036 (role:sim, `ai-ready`), after #1034:** the loader additions (§3, §4), fire points (§5), the fire step,
   stages and events (§6, §11), the garrison rules (§7), the fall and the roof rule (§8), the fire cloud and the cap
   (§9), spread (§10), state, hash and read API (§11); T-FIRE-1 to 11 and the soak T-FIRE-12; reference hashes
   re-recorded by the lead.
3. **#1035 (role:unreal), after #1036:** §12 (stages drawn, smoke column and ground volume, roof contract, burnt
   look in grey box until Codex's kit, HUD), the engine test gate, captures checked by the lead. The look itself is
   Codex's.

## 18. Not yet
Tracer and incendiary ignition (white phosphorus, thermobaric rounds, tank coax tracers into hay); fire from a
burning vehicle or prop next to a building, and from a building to props (bales, sheds, cars) and hedges;
wind (drift and spread downwind); fire spreading through a house room by room; men hurt or suppressed by fire and
smoke inside; putting a fire out; fire state kept between campaign battles (with #618); burning fields and woods
(`destruction.md` §18).
