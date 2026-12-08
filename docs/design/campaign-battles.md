# Campaign battles: attacking into held territory and defending it (v1: #270 designed)

*Designed here, not built. ADR-0011 decided the shape (a campaign map of regions, real-time battles on
large maps, no production in battle, one state across both). This page says **how a battle is made from
campaign state, how it is fought and how it ends, and what goes back**. Numbers: `data/campaign_rules.json`
(schema `data/schema/campaign_rules.schema.json`). The hand-off file from campaign to battle:
`data/schema/battle.schema.json`, worked example `data/maps/greybox_01/battle_assault_example.json`.
Background and sources: `docs/research/25-campaign-battles.md`. Sim and Unreal issues: §14.*

Design aim: **where you came from, how long the enemy has sat there, and what is next door decide the
battle before a shot is fired.** An attacker who walks into a region the enemy has held for three turns
meets foxholes, sandbags and garrisoned houses, and needs about three men for every defender; an attacker
who catches an army on the march fights a fair meeting engagement. Neighbouring armies arrive from the
edge their region is on. Artillery fires from where it actually is. **Realistic in shape** (prepared
defence, 3:1, reinforcement by road, killed vs wounded), **fun first in the clock** (battles end by
objective, by a broken force or by a time limit, never by mopping up the last rifleman).

Scope: only the campaign fields a battle needs (§2). Economy, recruitment, movement points and the turn
structure are not designed here (ADR-0011 "Not decided": the default is turn-based).

## 1. Terms
| Term | Meaning |
| --- | --- |
| region | a campaign map area with one owner (a faction or none) and **one battle map** (§3.2) |
| army | a campaign group of units with one owner, in one region |
| unit record | one squad or vehicle in an army, with a stable campaign id `uid` (integer, never reused) |
| battle file | `battle_<id>.json`: everything the sim needs to fight one battle (§12). Written by campaign code, read by the sim. It replaces the scenario file for campaign battles |
| side | one player in a battle: `attacker`, `defender` (or `relief`, `besieger`, `raider`, by type) |
| S | the battle map's `size_m` (map 01: 1,024 m; the 8 km maps: 8,192 m) |
| edge | `n`, `e`, `s`, `w`: a side of the square map. A region's neighbour lies across one edge (§3.2) |
| band(e) | the strip of the map within `D` metres of edge e (§4.1) |
| post | a capture point of `scenarios.md` §3, with a campaign meaning: a village, a crossroads, a hill. `key` posts decide who holds the region |
| strength | of a side: Σ over its counted soldiers of `cost / size` of their unit (`units.csv`) (§5.1) |
| turn | one campaign turn (default turn-based, ADR-0011) |
| `pct(x, p)` | integer rounding used for all splits: `(x × p + 50) div 100`, with p a whole percent. `pct(9, 25)` = 2, `pct(3, 50)` = 2, `pct(1, 20)` = 0 |

## 2. Campaign fields a battle needs
Only these; everything else about the campaign is later work.

| Record | Field | Meaning |
| --- | --- | --- |
| region | `id`, `name`, `owner` | faction id or null |
| | `map` | battle map id (`data/maps/<id>/`) |
| | `posts[]` | `id`, `name`, `at`, `radius_m`, `key` (bool): authored per map, like scenario points |
| | `neighbours[]` | `region`, `edge` (the edge of this region's map that faces it), `border_at` (a point on that edge where the road crosses; default the edge midpoint) |
| | `contested` | true after a stalemate (§9.3): both sides still have units in it |
| | `map_state` | what persists on this map between battles: field works (§4.3), building damage points per building (`buildings.md` §19.10, #267), post owners and meters |
| army | `id`, `owner`, `player`, `region` | |
| | `prep_turns` | full turns this army has stood in this region without moving or fighting a battle it lost (§4.3) |
| | `border_m` | when next to a battle: its road distance to the shared border, in metres (§6.2) |
| | `supply` | engineering supply points carried (§4.3) |
| | `units[]` | unit records |
| unit record | `uid`, `unit` | `units.csv` id |
| | `men` | fit men (≤ the unit's `size`); vehicles 1 |
| | `wounded` | men away wounded, with the turn they return (§9.2) |
| | `ammo` | 0..1, fraction of its basic load (§9.2) |
| | `fuel` | 0..1, vehicles only |
| | `rounds` | artillery only: shells left (§7) |
| | `pos` | its last position on this region's map, if it stayed after a battle (§9.3) |

## 3. Setting up a battle
### 3.1 When there is a battle, and of which type
At the end of the move phase, the campaign looks at every region with armies of two hostile owners, or an
army in a region owned by a hostile faction:

| Situation | Type | Sides |
| --- | --- | --- |
| An army moves into a region whose owner, or an army in it, is hostile; the hostile armies there did **not** move this turn | **assault** | mover = `attacker`; armies in the region = `defender` (no army but a hostile owner: an empty region is taken without a battle; garrisons that live in regions are campaign economy, later) |
| Two hostile armies move into the same region this turn, or the defender moved in this turn | **meeting** | both enter from their edges; the one whose region was the region's owner, or else the lower army id, is listed first |
| An army moves into a **contested** region where its own side still holds at least one post | **relief** | the region's friendly units + the mover = `relief` side (one player); the hostile units = `besieger` |
| An army is given the **raid** order (campaign UI) against a hostile region next door | **raid** | mover = `raider`; region's armies = `defender`. Raid targets: the defender's unit records the raider picked (artillery, logistics, EW trucks: units of class `artillery` or `truck`) |
| An army moves into a contested region where its side holds no post | **assault**, defender prep `hasty` (§4.3), units with `pos` start there | |

"Defence" is the assault seen from the defender's chair: the same battle file, the same rules.

**Who takes part:** the armies above, plus **reinforcements** from adjacent regions (§6). One battle per
region per turn; an army fights at most one battle per turn (as a main force or a reinforcement).

### 3.2 The map
**One battle map per region, always the same map** (v1). Reasons: a map is expensive content; damage,
field works and post owners can persist on it (§2 `map_state`); the player learns the ground. Each of a
region's neighbours lies across one edge of its map (authored with the region, like posts). Two neighbours
may share an edge (two roads in from the north). With 16–32 km maps later, a region may hold several maps
and the clash point picks one; nothing below depends on that.

**Map 01 as a region** (used in every example):

| Region | Map | Owner | Neighbours (edge of map 01, `border_at`) |
| --- | --- | --- | --- |
| **Brodek** | `greybox_01` | EDP | Haldov `s` (512, 0); Vresk `n` (512, 1023); Dravec `e` (1023, 520); Zelin `w` (0, 450) |

Posts: **farm** (206, 385) r 30, not key; **village** (512, 520) r 30, **key**; **ridge** (690, 720) r 30,
**key**. Haldov is ADC's, Vresk and Dravec are EDP's, Zelin is nobody's.

## 4. Deployment
### 4.1 Entry bands
```
D = clamp(round(S × entry_depth_frac), entry_depth_min_m, entry_depth_max_m)   # 0.06, 120, 500
band(s) = { y < D }         band(n) = { y ≥ S − D }
band(w) = { x < D }         band(e) = { x ≥ S − D }
```
Map 01: `round(61.44)` = 61 → **D = 120**, so band(s) is y 0–119, band(n) y 904–1023: exactly the start
zones of `scenario_demo.json`. An 8,192 m map: `round(491.52)` = **492**.

An attacker (or raider, or relief force) deploys in the band of each edge it entered by: the edge facing the
region it came from. Two attacking armies from two regions get two bands. In a meeting, each side deploys in
its own band(s).

### 4.2 The defender's ground
```
G = clamp(round(S × gap_frac), gap_min_m, gap_max_m)     # 0.25, 250, 2500
```
The defender deploys anywhere at least `G` metres from every attacker band: for an attacker from the south,
`y ≥ D + G`; from the north, `y < S − D − G`; west `x ≥ D + G`; east `x < S − D − G`. Several attacker edges:
all of these at once. The zone is always an axis-aligned rectangle (or empty: then the defender deploys in
the band opposite the first attacker edge). Map 01, attacker from Haldov (south): G = **256**, defender zone
**y ≥ 376**: the farm (y 385), the village and the ridge are inside; the attacker starts 256 m from the
nearest defender. 8 km map: G = 2,048 m, about the reach of the heavy weapons' useful fire.

**Why a gap:** the attacker must cross ground to reach the defence (real), and the defender cannot sit in
the attacker's band at tick 0 (fun). The gap is not a wall: either side may move anywhere after tick 0.

**Deployment phase** (presentation, before the sim starts): each side places its units inside its zone;
the AI or the "auto-deploy" button uses §4.5. The result is the battle file's `at`, `garrison` and `dug_in`
values (§12); the sim loads the finished file. A unit with `pos` from an earlier battle on this map starts
at `pos` and cannot be moved in deployment.

### 4.3 Defender preparation
The defending army's **tier**, from its `prep_turns`:

| Tier | When | The defender may |
| --- | --- | --- |
| `hasty` | `prep_turns` 0 (arrived last turn), or a contested region | deploy anywhere in its zone; start units **garrisoned** (`buildings.md`: they are already inside at tick 0) |
| `prepared` | `prep_turns` ≥ `prepared_turns` (1) | + start infantry and engineer squads **dug in** (foxholes, below) |
| `fortified` | `prep_turns` ≥ `fortified_turns` (3) **and** the army has an engineer unit (class `engineer`) | + build **sandbag lines** (below) |

A meeting engagement has no defender and no tiers. Several defending armies: each army's units use that
army's tier.

**Foxholes (dug in).** A squad marked `dug_in` gets a **fighting position** under each of its men's spawn
cells. Positions are a new per-cell flag on the map, not a feature: no movement cost, no effect on sight.
They stay on the map for the rest of the battle (and in `map_state` afterwards) and **anyone, of either
side,** who stands still in one uses it:
- a soldier on a position cell who did not move last tick has cover class **heavy against every shooter and
  every blast**, whatever the direction (`combat.md` §3.1 takes the better of this and the built rule);
- against blast (`indirect-fire.md` §5.2) his posture exposure is `pinned` (0.35) even when he is not.

**Sandbag lines.** In `fortified`, the defender may draw lines (polylines of whole-metre points) inside its
zone, total length ≤ `works_m_per_engineer` (150 m) × engineer units in the army, and ≤ the army's `supply` /
`supply_per_m` (1) metres. At load they are added to the map as `wall` features after the map's own
features (`maps.md` §3: wall rules, precedence and road gaps unchanged). They cost supply once and stay in
`map_state`.

**What it buys** (research §2): a man in a foxhole is hit by rifles 0.6 × (1 − 0.5) = **0.30** as often as
in the open, and by a mortar burst 0.35 × 0.4 = **0.14** against 0.6 crouched in the open; a garrisoned man
0.16 against rifles. A `prepared` platoon is worth about three in the open, the 3:1 rule's ratio. It is lost
the moment the men get up and move.

### 4.4 Scouting: what each side knows at tick 0
- **Both:** the whole map's terrain and features, every post and its owner, both sides' zones and bands,
  and the other side's **unit list** (the campaign shows army compositions, as Total War does). Not positions.
- **Defender:** which edges the attacker enters by (it watched him come).
- **Attacker: intel ghosts.** For each defender unit, in battle-file order, the campaign draws `u` (campaign
  RNG). With
  ```
  p = min(intel_cap, intel_base + intel_recon × recon units + intel_uav × UAV units)   # 0.8, 0.2, 0.2, 0.3
  ```
  counted over the attacking armies (role `recon`, role `uav`), halved for a garrisoned or dug-in unit:
  if `u < p`, two more draws `a, b` give a ghost at `at + (tri(a), tri(b)) × intel_error_m` (150 m; `tri` as
  `indirect-fire.md` §1), clamped into the map. The ghosts go into the battle file (`intel`) and show as
  hud ghosts (`hud.md` §8.2) aged "before battle". They never update; real spotting replaces them. The
  opponent AI attacker starts with the same ghosts as contacts (`opponent-ai.md` §3.2): no cheating.
- Map 01 example: the ADC army has one recon team → `p = 0.4`; the five garrisoned or dug-in EDP units
  0.2 each, the MBT and the mortar 0.4. Of the seven EDP units, 5 × 0.2 + 2 × 0.4 = **1.8** show up as
  ghosts on average, each up to 150 m off.

### 4.5 Auto-deploy (AI defender, and the button)
In tier order of value: one line squad per key post, garrisoned in the post's nearest building with
capacity if there is one within the post's radius + 50 m, else dug in (if the tier allows) at the post
centre; then one squad on each other post; teams (MG, AT) beside the squads on the post nearest the
attacker's band; vehicles 150 m behind the post farthest from the attacker (`opponent-ai.md` §5.5
stand-off); mortars at the zone point farthest from the attacker band that is within their range of every
post. Attackers spread across their band at 40 m intervals, line squads in front.

## 5. Objectives and how a battle ends
### 5.1 Shared rules
**Counted soldiers** (for strength): living, on the map or not yet arrived (§6), in a squad that is not
broken. Withdrawn soldiers (§5.4) are no longer counted. **Start strength** = strength at tick 0 with every
reinforcement counted at its listed men.

Checked at the end of every step while the outcome is running, after points (`scenarios.md` §6, steps
9–11 are replaced by these):
1. **Gone:** a side with no soldiers on the map and none still to arrive loses: reason `destroyed` if it
   never withdrew a soldier, else `withdrew`.
2. **Rout:** a side whose strength < `rout_ratio` (0.25) × its start strength loses: reason `rout`.
   **Fun first:** a beaten force does not have to be hunted to the last man. The HUD warns at
   `rout_warn_ratio` (0.4).
3. **Objective** of the type (§5.2).
4. **Time** at `time_limit_s` (by type).
Both sides losing in one step: `draw`, reason of the first rule that hit. Outcome is set once and frozen,
as `scenarios.md` §5.

Posts use the capture rules of `scenarios.md` §3 unchanged (who counts, meter, hysteresis). **Tickets are
off** except in a meeting.

### 5.2 Per type
| Type | Posts at start | Attacker-side win (objective) | Other side wins | At the time limit | Time limit (map 01 / 8 km) |
| --- | --- | --- | --- | --- | --- |
| **assault** | defender owns all (or as in `map_state`) | it has owned **every key post** without a break for `hold_s` (120 s) | — | attacker owns all key posts: attacker wins `objective`; owns none: defender wins `time`; split: `draw` `time` (a **stalemate**, §9.3) | 1,800 / 3,600 s |
| **meeting** | all neutral | — (control mode, `scenarios.md`: tickets 300, bleed by points held) | — | more tickets wins `time`; equal `draw` | 1,800 / 3,600 s |
| **relief** | as in `map_state` | **link-up**: `linkup_squads` (2) unbroken squads of the arriving force each with centroid within `linkup_m` (150 m) of a post the relief side owns, at the same step | besieger: owns every post for `hold_s` | besieger wins `time` (the pocket is still cut off: the region stays contested) | 1,800 / 3,600 s |
| **raid** | as in `map_state`; posts do nothing | every raid target destroyed (vehicles dead, squads with no living member) **and then** the raider has no soldier left on the map | — | raider units still on the map are **captured** (§9.1); raider wins `objective` if every target was destroyed, else defender wins `time` | 900 / 1,800 s |

The assault's hold is **fun first** (a last-second dash onto the ridge does not take a region) and realistic
(a position is taken when the counter-attack fails, not when the first man reaches it).

### 5.3 Map 01 assault, end conditions in numbers
ADC start strength = 4 × 105 (rifle squads) + 90 (MG) + 140 (AT) + 760 (MBT) + 120 (recon) = **1,530**; rout
below **382.5**. EDP start strength = 3 × 90 + 80 + 125 + 620 + 160 (mortar) on the map + 2 × 90 + 380 (IFV)
arriving from Vresk = **1,815**; rout below **453.75**. ADC must own the village and the ridge together for
2,400 steps; the farm is not key (taking it is a means: a covered start for the attack on the village).

### 5.4 Withdrawal and exits
**Exit edges:** attacker, raider and relief side: the edges they entered by. Defender and besieger: every
edge whose neighbour region its owner holds (Brodek: `n` Vresk, `e` Dravec). Meeting: each side's entry edges.
A side with no exit edge is **encircled** (§9.1).

**`Withdraw` command** (squad): a pathed `Move` (fast pace) to the nearest cell of any of its side's exit
bands, where the exit band is the strip within `exit_band_m` (20 m) of an exit edge. A squad leaves the
battle at the end of the step in which **every living member** is in an exit band, it is not garrisoned, and
it has `Withdraw` as its order **or is broken** (broken men who run off the map are stragglers: they survive).
It is removed from the world and recorded `withdrawn` with its living men. Vehicles likewise. The HUD's
"Withdraw all" sends `Withdraw` to every own squad. Withdrawing is how a player saves a force from a lost
battle; withdrawn units go to the neighbour region across the edge they left by.

## 6. Reinforcements
### 6.1 Who
Every army of a side in a region **adjacent** to the battle region that is not in a battle of its own this
turn (and, later, has the movement points; campaign rule). At most `max_reinforcing_armies` (2) per side; the
player picks (the AI takes the nearest by `border_m`). It enters by the edge facing its region, at that
neighbour's `border_at` point pushed into the map by `D / 2` (map 01 from Vresk: (512, 1023 − 60) = **(512, 963)**).

### 6.2 When
```
arrive_s = march_base_s + round(border_m / march_mps)        # 120 s + distance at the slowest unit's march speed
march_mps = 1.0 if the army has any unit of class infantry or engineer, else 4.0
```
Infantry marching at 1 m/s (3.6 km/h with halts and deployment) set the pace; an all-vehicle column makes
4 m/s (14.4 km/h on roads in tactical order). Map 01: EDP army `edp_a2` in Vresk, `border_m` 600 →
120 + 600 = **720 s** (tick 14,400). **Fun first:** real reinforcement over 600 m is faster than 12 minutes;
the base 120 s is "the order reached them".

### 6.3 How many at once
From `arrive_s` on, one squad every `entry_interval_s` (5 s) in the army's unit order, each with
`SpawnSquad` at the arrival point, **if**:
- the side has fewer than `side_cap_soldiers` living soldiers on the map (battle file; from
  `campaign_rules.json` → `side_cap` by map size: 100 on map 01, 400 on 8 km maps: half the slice's 800
  each), counting the newcomer's men; and
- no enemy soldier is within `arrival_clear_m` (150 m) of the arrival point (the road is cut: they wait).

Otherwise it waits and tries again every `entry_interval_s`. The same queue also holds a side's **initial**
units beyond the cap: they enter at the side's first entry band point from tick 0 as room frees up (Total
War's off-map reserves). Units still waiting at the end are `not_arrived` (§9.1): unharmed, still in their
army.

## 7. Off-map support
### 7.1 Which assets
An **asset** is a unit record of class `artillery` (`units.csv`: howitzers, rocket launchers) that is:
1. in an army taking part in the battle (artillery is **always off-map** in v1: on map 01 no gun can fire
   anyway, since the map is smaller than the 1.5 km minimum range). The one exception: a defender's gun
   picked as a **raid target** stands on the map as a force (its gun park is what the raid is for) and
   does not fire; or
2. in a friendly army in an adjacent region (it fires from there; it does not move).

Its **firing point** F: the midpoint of its edge (case 1: the side's first entry edge; for a defender, the
first of its exit edges; case 2: the edge facing its region), pushed out of the map perpendicular to the edge
by `max(standoff_m[weapon], border_m)` (case 1: just `standoff_m`): howitzers 4,000 m, rockets 6,000 m.
It is **in the vicinity** if the map centre is within its weapon's `[min_range_m, range_m]` from F. Mortars
(role `mortar`) are on-map squads as today.

### 7.2 Calling it
New command `SupportMission` (asset, target P). It follows `indirect-fire.md` §3 exactly, with the **tube
at F** (outside the map: allowed for this one position), and these differences:
- validity: the asset has rounds left; `distance(F, P)` in `[min_range_m, range_m]`; P inside the map;
- ready at tick `call_delay_s × 20` (30 s: the guns are laid already; the radio and fire direction take the
  time); a new mission needs no new set-up (it never moves);
- each launch spends one of its `rounds` (§2); the mission sheaf is `min(mission_rounds, rounds)`;
- observation (ranging, `adjust_rounds`) is the side's, exactly as built: an observer on the map makes it
  accurate; no observer, it fires at `spread_first_m`;
- it cannot be spotted, hit or killed (counter-battery: later). Kill credit: the asset.

**Map 01 example:** ADC gun `adc_artillery` (howitzer_155) in the attacking army. F = (512, 0) pushed south
4,000 m = **(512, −4000)**. Village P = (512, 520): distance 4,520 m, inside [1,500, 30,000]. Time of flight
`round((10 + 2 × 4.52) × 20)` = round(380.8) = **381 ticks**. Mission sent at tick 0, an ADC observer
watching the village: launches 600 (s 100), 981 (s 62.5, after the adjust wait), 1,362 (s 25), then every
300 ticks (4/min): 1,662, 1,962, 2,262; impacts 981, 1,362, 1,743, 2,043, 2,343, 2,643. Six of its 30 rounds
gone in 83 s of firing. One gun is light support; three assets are a battery.

### 7.3 Air (later)
Same model: an asset with `sorties` instead of rounds, a call delay and an attack run. Not in v1.

## 8. In-battle supply (only what write-back needs)
- **Ammo:** each squad has `ammo` from its record. Every `Shot` (and every `RoundLaunched` of an on-map
  mortar) by a member spends `1 / L` where `L = men_start × basic_load[weapon kind]` of the unit's **first**
  weapon (`campaign_rules.json` → `basic_load`: small arms 210 shots a man, MG 1,000, cannon 40, ATGM 6, HE 30
  …). Below `low_ammo` (0.25) the squad's cooldowns double (the suppression cooldown multiplier rule,
  `combat.md` §4.3); at 0 it does not fire. **Realism:** a rifleman carries ~210 rounds (7 magazines); an
  ATGM team 4–6 missiles.
- **Fuel:** each vehicle's distance moved is summed; write-back takes `km / range_km[class]` off `fuel`.
  No in-battle effect in v1.
- Off-map `rounds`: §7.2.

## 9. Write-back
### 9.1 What the sim returns (the battle result)
| Field | Content |
| --- | --- |
| outcome | `won` (winner, reason) or `draw` (reason), end tick, grade (§9.4) |
| per unit `uid` | status: `on_map`, `withdrawn` (+ edge), `destroyed`, `captured`, `not_arrived`; men alive; `ammo` now; distance driven; vehicle state (hp, immobilised, the `vehicles.md` §8 flags); position (if on map) |
| per asset `uid` | `rounds` left |
| posts | owner and meter `m` of each |
| map state | fighting positions (cells), sandbag lines, building damage: `buildings[]` of `{id, damage}` for every building with damage > 0 (`buildings.md` §19.10, #267) |

**At the end, units still on the map:**
- the winner's, and both sides' in a draw: stay, status `on_map`, keep their position as `pos`;
- the loser's, if it has an exit edge: they retreat to the neighbour across its first exit edge. After a
  **decisive** defeat (§9.4) each squad loses `pct(men, pursuit_pct)` (20) men; immobilised vehicles are
  lost (`destroyed`); after a marginal one, nothing;
- the loser's, if **encircled** (no exit edge): `captured`, all of them. Raiders left on the map at the time
  limit likewise.

### 9.2 What the campaign does with it
- **Casualties** per unit = men at start − men alive after §9.1 (withdrawn men are alive). Killed = `pct(casualties,
  kia_pct)` (25), the rest **wounded**. The side that holds the field (winner; both in a draw) recovers its
  wounded; the loser recovers `100 − loser_wounded_captured_pct` (50)% of its, the rest are prisoners.
  Recovered wounded return to their unit after `wounded_return_turns` (2) turns: `pct(wounded,
  wounded_return_pct)` (50) of them; the rest are invalided out. A unit with 0 men and no one returning is
  deleted; a destroyed vehicle is deleted.
- **Ammo, fuel, rounds:** copied back.
- **Posts and region:** see §9.3.
- **`prep_turns`:** reset to 0 for every army that fought, except a defender who won (it stays dug in: its
  foxholes are still there in `map_state`).
- Survivors keep their `uid`. Nothing is renumbered: the round-trip test (§13, T-CB-1) checks it.

Example: EDP rifle squad 1103 (8 men) ends on the map with 5; EDP lost decisively and Vresk is EDP's: it
retreats to Vresk and loses `pct(5, 20)` = 1 → **4 men**. Casualties 4: killed `pct(4, 25)` = 1, wounded 3,
of which EDP (the loser) recovers `pct(3, 50)` = 2; after two turns `pct(2, 50)` = 1 returns. Squad 1103
is 4 men next turn and 5 two turns later.

### 9.3 What the result does to the region
| Result | Region |
| --- | --- |
| attacker (or relief, or meeting winner) wins | owner = winner's faction; `contested` false; posts kept as they ended (the winner owns all key posts or the loser left) |
| defender (or besieger) wins | owner unchanged; the attacker's units have left; `contested` false (relief lost: true, the pocket is still there) |
| draw (stalemate) | owner unchanged, **`contested` true**: both sides' units stay at their `pos`, posts as they ended; next turn either side may attack again (§3.1 rows 3 and 5), with no preparation |
| raid | owner unchanged whatever happens; destroyed targets are gone |

### 9.4 Grade: decisive or marginal
`lossW`, `lossL` = 1 − (end strength + strength withdrawn) / start strength, for winner and loser.
- **decisive** if the loser's reason is `destroyed` or `rout`, or it is encircled, or `lossL − lossW ≥
  decisive_margin` (0.2);
- otherwise **marginal**. A draw has no grade.
- **pyrrhic** (a label, no rule): `lossW ≥ 0.5`.

A decisive defeat costs pursuit losses (§9.1) and the loser's armies are **disordered** for one turn (they
cannot attack; campaign rule). A marginal defeat costs only the ground. **Why:** a battle you lose but leave
in good order should be recoverable; one you lose by staying too long should hurt.

## 10. Auto-resolve (placeholder)
For battles the player does not fight (AI vs AI, or the player's choice). One formula, testable later
against played battles (§14, S4).

1. Strength per side, over its units in the battle and its reinforcements:
   ```
   s(u) = cost(u) × men / size × (0.5 + 0.5 × ammo)            # one unit
   S = Σ s(main forces) × prep_mult + reinforce_mult × Σ s(reinforcements)
       + Σ cost(asset) × min(1, rounds / 30)                     # off-map support
   ```
   `prep_mult`: defender only: hasty 1.25, prepared 1.75, fortified 2.25; meeting and attacker 1.0.
   `reinforce_mult` 0.75 (they come late).
2. One draw `u`; luck `k = 0.8 + 0.4u`. `r = S_att × k / S_def`. Attacker wins if `r > 1`; else the defender
   (ties hold). Relief: the relief side is the attacker; raid: the raider (a raid "win" destroys
   `pct(targets, 50)` targets, at least one).
3. `q = min(r, 1/r)` (closeness, 0..1). Loser's loss `lossL = 0.3 + 0.4 × (1 − q)`; winner's `lossW = 0.35 × q²`.
4. Apply losses per side: men to lose `n = pct(total men, round(loss × 100))`; each unit loses
   `floor(men × loss)`; the remaining men to reach `n` go one each to units in descending order of
   `men × loss − floor(men × loss)`, ties by lower `uid` (vehicles are units of 1 man: they die in this
   step). Ammo: winner −0.3, loser −0.5 (floor 0). Assets spend `min(rounds, 12)`.
5. Grade by §9.4 (with `lossW`, `lossL`), write-back as §9.2 (no positions: auto-resolve never leaves a
   stalemate; the loser always retreats). **Fun first:** a computed battle must settle something.

**Map 01 example** (the forces of §5.3, all ammo 1): ADC main 1,530 + gun 640 × 1 = **2,170**. EDP main 1,255
× 1.75 = 2,196.25 + 0.75 × 560 = 420 → **2,616.25**. `r = 0.8294 × k`: even best luck (k = 1.2) gives 0.995,
so **ADC cannot win this by auto-resolve**; it must fight it or bring more. With `u = 0.5` (k = 1): q =
0.8294, EDP wins, `lossL` (ADC) = 0.3 + 0.4 × 0.1706 = **0.368**, `lossW` (EDP) = 0.35 × 0.6879 = **0.241**;
margin 0.127 < 0.2: **marginal**. ADC's 47 men lose `pct(47, 37)` = 17.

## 11. Zoom and readability (for the Unreal lane)
Battle maps up to 32 km are far bigger than a normal RTS map. `hud.md` §3 has three camera bands; campaign
battles add a fourth:

| Band | Height | What the player reads |
| --- | --- | --- |
| close / tactical / operational | 12 / 90 / 1,500 m | as `hud.md` §3 |
| **map table** | ≥ 3,000 m (8.8 km fits an 8 km map across at FOV 50°) | the whole battle as a staff map |

**Map table view:**
- The camera pitches to straight down as it rises past 3,000 m. Ground is drawn as a **map**, not a
  photograph: terrain classes from the sim grid in flat map colours, contour lines from the sim heights
  every 10 m, roads and buildings as plan shapes. Same data as the sim: it cannot lie.
- **Unit symbols**, screen-space, 28 px: military-standard frames (APP-6 style: rectangle own, diamond
  enemy; an open standard, research §5) with a type glyph (infantry ✕, armour oval, mechanised both,
  artillery dot, recon diagonal, MG, AT, engineer, mortar) and the men left as a small number. Own and
  allied in faction colour; enemies only where spotted; **ghosts** (§4.4, `hud.md` §8.2) as dashed frames.
- **Declutter:** symbols of one side and one type closer than 24 px merge into one symbol with a count
  ("×3"); clicking it selects all of them.
- **Posts:** circles with owner colour and the meter ring of `hud.md` §7.5; key posts carry a star; the
  assault's hold timer as a ring around the star.
- **Bands and edges:** the side's own entry/exit edges as coloured bars on the map border; the defender
  zone outlined during deployment only.
- **Reinforcements:** an arrow at each arrival point with the army's name and a countdown ("Vresk group
  11:40"), and "waiting: road cut" when §6.3 holds them.
- **Support panel** (side of screen, every band): each asset with its weapon, rounds left, and state (ready,
  setting up, firing *n* left). Missions as dashed circles at P (`indirect-fire.md` §9).
- **Strength bars** replace the ticket bars in the top bar for non-meeting types: both sides' strength /
  start strength, with the rout line at 25% and a warning colour below 40%. The assault's top bar also
  shows the hold timer when the attacker owns every key post.

**Unreal reads** (new, const, after S1–S3): the battle type and sides' roles; posts with `key`; each side's
bands, zone and exit edges; strength and start strength per side; the reinforcement queue (army, arrival
point, `arrive_s`, waiting reason); assets (F, weapon, rounds, state); intel ghosts; the outcome with grade.
Commands sent: `Withdraw`, `SupportMission`. Deployment UI edits a copy of the battle file before load
(§4.2).

## 12. Data
### 12.1 `data/campaign_rules.json`
Every number above, keyed by block: `deploy`, `prep`, `intel`, `end`, `types` (per type `time_limit_s` by map
size, `hold_s`, `linkup_*`), `withdraw`, `reinforce`, `side_cap`, `support`, `supply` (`basic_load` per weapon
kind, `low_ammo`, `range_km` per class), `writeback`, `grade`, `autoresolve`. Schema
`data/schema/campaign_rules.schema.json`. Not read by any code yet.

### 12.2 Battle file: `data/maps/<map>/battle_<id>.json`
Schema `data/schema/battle.schema.json`. Written by campaign code at battle start (and by hand for tests); the
example `battle_assault_example.json` is §5.3's map 01 assault. Fields:

| Key | Meaning |
| --- | --- |
| `version`, `id`, `map`, `doc` | as scenarios |
| `type` | `assault`, `meeting`, `relief`, `raid` |
| `time_limit_s` | from `campaign_rules.json` → `types` |
| `side_cap_soldiers` | §6.3 |
| `sides[]` | exactly two: `player`, `faction`, `role` (`attacker`/`defender`, `meeting`/`meeting`, `relief`/`besieger`, `raider`/`defender`), `prep` (`hasty`/`prepared`/`fortified` for defender and besieger, `none` otherwise), `entry` (edges; empty for defender and besieger), `exit` (edges; empty = encircled), `zone` (polygon: its deploy zone, §4.1–4.2) |
| `posts[]` | `id`, `name`, `at`, `radius_m`, `owner`, `key` |
| `forces[]` | `uid`, `player`, `unit`, `men`, `at`, `ammo`; optional `garrison` (building id), `dug_in` (bool), `pocket` (bool, relief), `target` (bool, raid target) |
| `reinforcements[]` | `army`, `player`, `edge`, `arrive_at` (point), `arrive_s`, `units[]` (`uid`, `unit`, `men`, `ammo`) |
| `support[]` | `uid`, `player`, `unit`, `rounds`, `fire_from` (F, may be outside the map) |
| `works[]` | `player`, `kind` (`sandbag`), `line` |
| `positions[]` | fighting-position points carried in `map_state` from earlier battles (cells: point div 2) |
| `buildings[]` | optional: `id`, `damage` (points) of each damaged building, carried in `map_state` (`buildings.md` §19.10, #267) |
| `intel[]` | attacker ghosts: `uid` of the defender unit, `at` |

The sim never computes §4 or §6.2: the campaign writes their results into the file, so the sim side is a
loader plus rules, and each half is tested alone.

## 13. Tests the sim must pass (T-CB)
Map 01 unless stated; battle files built in the test or loaded from `battle_assault_example.json`.
- **T-CB-1 (round trip):** load the example, step 0 ticks, produce the result: every `uid` appears once,
  status `on_map` (reinforcements and assets `not_arrived` / unchanged), men and ammo as loaded, posts as
  loaded. Spawned squads have exactly `men` members (fewer than `size` is allowed; 0 is a load error).
- **T-CB-2 (garrison and dug in at start):** squad 1101 is `Garrisoned` in village_house_1 at tick 0 with 8
  men in slots (`buildings.md` §6.2 order, Q toward the nearest attacker band cell); a soldier of 1103 on its
  position cell, halted, has cover heavy against a shooter on every side (N, E, S, W at 100 m) and blast
  exposure 0.35 × 0.4 at 6 m; after it moves one cell off, the built values return. An ADC soldier halted on
  that cell later gets the same cover.
- **T-CB-3 (sandbags):** a `works` line becomes `wall` cells after the map's features; a road cell under it
  stays clear (`maps.md` §3 rule 3).
- **T-CB-4 (assault end):** the hold counts steps that end with the attacker owning every key post. ADC owns
  village and ridge at the end of step t and every step after: wins `objective` at step t + 2,399 (the
  2,400th in a row), not at t + 2,398; losing either in between resets the count to 0. Time limit with the split village ADC / ridge EDP:
  `draw`, `time`.
- **T-CB-5 (rout and gone):** kill or break EDP soldiers until strength < 453.75 (reinforcements counted):
  EDP loses `rout` that step. A side whose last squad withdraws: loses `withdrew`.
- **T-CB-6 (withdraw):** a squad given `Withdraw` paths to the nearest exit band; it leaves the step its last
  living member enters the band; a squad whose members are in the band but not ordered and not broken stays;
  a broken squad in the band leaves. A garrisoned squad does not leave until out.
- **T-CB-7 (reinforcements):** `edp_a2` with `arrive_s` 720: first `SpawnSquad` at tick 14,400 at (512, 963),
  then every 100 ticks; with an ADC soldier at (512, 900) (63 m away) nothing enters until it is killed or
  moves 150 m off; with `side_cap_soldiers` reached, the next squad waits until a soldier dies or withdraws.
- **T-CB-8 (support):** §7.2's mission exactly: launches 600, 981, 1,362, 1,662, 1,962, 2,262, impacts +381,
  `rounds` 30 → 24; a mission on a point outside the map is dropped; an asset with F = (512, −1000) firing at
  (512, 400) (1,400 m < `min_range_m` 1,500) is dropped; with `rounds` 2 the mission is 2 rounds.
- **T-CB-9 (ammo):** a rifle squad of 9 with `ammo` 0.3 and `L` = 1,890 has doubled cooldowns after 95 shots
  (0.3 − 95/1890 = 0.2497 < 0.25), and fires nothing once ammo ≤ 0.
- **T-CB-10 (result and grade):** the §9.2 example (8 → 5 alive → pursuit → 4) and the grade rules; the
  encircled loser's on-map units come back `captured`.
- **T-CB-11 (auto-resolve):** §10's example: S 2,170 vs 2,616.25; with `u` = 0.5 EDP wins, losses 0.368 /
  0.241, marginal, ADC loses 17 men (unit split as step 4); with any `u` ADC never wins.
- **T-CB-12 (determinism):** the example assault run for 4,800 ticks with a scripted ADC advance and a
  support mission gives the same hash on Linux and Windows (CI compare); every new field (ammo, positions,
  reinforcement queue, asset state, hold timer, outcome) is in `stateHash()`.

## 14. Build order
- **Lead (`role:lead`):** validator for `campaign_rules.json` and `battle_*.json` (schemas + cross-checks:
  unique `uid`s; units exist and match the side's faction; `men` 1..size; `at` inside the side's zone;
  `garrison` names a building of the map with capacity ≥ men (+ others in it); `dug_in` only for
  infantry/engineer units with side prep `prepared`/`fortified`; `works` only for `fortified`, inside the
  zone; posts as `scenarios.md` §10; support units of class `artillery`; raid targets belong to a defender;
  relief has a `pocket` force). Merged before S1 reads the files.
- **Sim S1 (`role:sim`):** battle-file loader, spawn with `uid`s and `men`, garrisoned and dug-in starts,
  fighting positions, sandbags, result struct; T-CB-1 to 3, 10 (result part). Pairs with the snapshot hedge
  #265 and the reconciliation's handover spike.
- **Sim S2:** end rules by type (§5), rout, `Withdraw`, exits, encircled, grade; T-CB-4 to 6, 10.
- **Sim S3:** reinforcements, side cap, off-map support, ammo and fuel counters; T-CB-7 to 9, 12.
- **Sim S4:** campaign side: write-back (§9.2–9.3) and auto-resolve (§10) as a `simcore` campaign module;
  T-CB-11; later a soak that compares auto-resolve with played AI-vs-AI battles.
- **Unreal:** deployment phase UI, map-table band, symbols, strength bars, reinforcement and support
  markers (§11), after S1–S3.
- **Design (this lane):** opponent AI for assault and defence (the control-mode AI treats every
  defender post as home and sends the rest out; a defender needs a hold-and-counter-attack mode), after S2.

## 15. Not in v1
Several maps per region; campaign garrisons without an army; mines and wire; engineers building in
battle (ADR-0011's default "yes" needs the engineer rules of M4); counter-battery; air support; supply
trucks resupplying in battle; surrender of individual squads; weather and night from the campaign;
civilians.

## 16. Taste calls for the PO
1. **One map per region** with damage and field works that persist (§3.2), rather than a map chosen by
   where the clash happens.
2. **A battle ends when a side's strength falls below 25%** (§5.1 rule 2), not at the last man.
3. **Assault needs every key post held for 2 minutes** (§5.2); a split at the time limit is a stalemate and
   the region stays contested.
4. **Defender preparation grows with turns held**: hasty (garrisons) → prepared after 1 turn (foxholes) →
   fortified after 3 turns with engineers (sandbags) (§4.3).
5. **The attacker sees each defender with 20–80% chance as a rough ghost** at the start, from its recon
   (§4.4); the defender sees the attacker's composition but not positions.
6. **Reinforcements arrive at march speed from the edge facing their region**, after 2 min plus 1 s per metre
   for foot armies (§6.2).
7. **Artillery is always off-map** in v1, 4 km behind its edge, ready 30 s after the start, with real shell
   counts from the campaign (§7).
8. **1 killed for 3 wounded; half the wounded return after two turns** (§9.2).
9. **A raid must get out:** raiders still on the map at the limit are captured (§5.2).
10. **Auto-resolve favours a prepared defender** (×1.75): with map 01's forces ADC cannot win it without
    fighting (§10).
