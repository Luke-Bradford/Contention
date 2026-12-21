# 53. Wrecks as cover: what a dead vehicle does to a fight, and a prototype (#1319)

Background for `docs/design/wrecks.md`: why a wreck should be cover, the numbers the rule uses, how the footprint
behaves on the 2 m grid, and a prototype measured on `main` 58e228b (2026-12-21). The expected values of the
design's worked examples and T-HULK-1 are reproduced by `53-wrecks-examples.py` in this folder.

## 1. Why wrecks and stopped vehicles are cover
- **Armour covers infantry.** In city fighting the lead vehicles "provided cover to dismounted infantry and
  immediate firepower" while the vehicles behind dealt with strongpoints (US Army, *Tanks in Cities?*,
  https://www.army.mil/article/286862). A tank that cannot move is still a steel wall a man can lie behind; so is
  its wreck.
- **Debris is cover and an obstacle.** US urban doctrine notes that the rubble shellfire makes "can be used for
  cover but may restrict the movements of attacking troops" (FM 3-06.11 ch. 4,
  https://www.globalsecurity.org/military/library/policy/army/fm/3-06-11/ch4.htm). A wreck on a road is both: the
  infantry gain a position, the vehicles lose a lane.
- **The PO's ask** (ADR-0013, 2026-12-21): squads that "make good use of available terrain and destroyed vehicles
  for cover".

No doctrine source found in the time given says "use the wreck"; the rule rests on the physical argument (steel
between you and the shooter) and on the PO's ask.

## 2. What a hull stops, and how long a wreck burns
- **What it stops.** The game's own armour numbers say it: `units.csv` gives a main battle tank's side 6–10 and an
  IFV's 4 on the scale where the 12.7 mm HMG penetrates 3 and the 30 mm autocannon 5. Using the hulk's side armour
  as the stop threshold (`wrecks.md` §4.2) makes a tank wreck stop HMG and light autocannon fire and a burnt-out
  truck stop no more than a wall, with no new number. The heavy row's `block_pen` 2 is kept as a floor, so no hulk is
  ever worse than a wall. Rounds above the threshold "go through": that overstates what reaches a man lying behind a
  3.6 m-wide hull (a shaped-charge jet that pierces one side rarely leaves the other), accepted so one rule serves.
- **How long it burns.** No reliable figure was found: gaming forums report anything from a flash to "days", and the
  WWII Sherman data speaks of how often tanks burned (wet stowage cut it to 10–15 % of penetrations), not for how
  long (search results, 2026-12-21; nothing citable). A fuel and ammunition fire in a closed hull plausibly burns
  for an hour or more. The design takes **180 s**, fun first: the presentation's wreck fire (#907) already burns 150
  s and fades over 30 s, and three minutes denies the wreck for one phase of a fight, as the burning car's 120 s
  does (`destruction.md` §4).
- **The cloud.** A burning vehicle throws up a thick column. Ours is the built fire cloud, a disc of radius 8 m
  (a grenade screen's size) round the wreck: it hides men near it, which the heat rule (§5.4 there) keeps from
  being the place to stand.

## 3. The footprint on a 2 m grid
Hull sizes (gun excluded) of the vehicle types the fictional roster stands in for, from public specifications,
rounded: main battle tanks 6.9–7.9 m long by 3.6–3.8 m wide; tracked and wheeled IFVs 6.5–7.6 by 3.1–3.6; 8×8
APCs 7.0–7.9 by 2.7–3.0; light tactical vehicles 4.6–6.2 by 2.2–2.5; self-propelled guns 6.2–7.5 by 3.2–3.5. The
data takes one value per class inside each range (`wrecks.md` §3.1); they are approximations for fictional vehicles
(ADR-0008).

**Rule P is unbiased.** Taking the cells whose centre lies inside the rotated hull rectangle (the map's own polygon
rule) gives, over sub-cell positions and headings, a mean count equal to the area / 4 to two decimals
(`53-wrecks-examples.py`: mbt 6.82 against 6.84, truck 3.74 against 3.75), with a spread of 3–9 cells for a tank.
Alternatives were worse: "every cell the rectangle touches" adds about half a cell's width all round (a tank of 8–15
cells, 10 × 6 m at worst), and inflating the rectangle by a margin over-covers when P sits on a cell centre. The
vehicle's own cell is always added so a hulk is never empty on open ground.

**Reach.** With `length_m ≤ 8` and `width_m ≤ 4` no footprint cell is more than two cells (Chebyshev) from the
vehicle's cell: 28,800 placements at 8 × 4 m, never 3. That keeps every hulk cell inside the LOS peek distance of
its own vehicle, so a live immobilised tank is never hidden by itself.

## 4. Prototype and measurements
**Prototype** (scratch, not committed): a copy of `simcore` at 58e228b with the rule behind environment switches —
`Feature::BurningHulk` appended, the hulk step after the apply step, the footprint of §3, the stop-armour rule on
struck rounds, own-hulk concealment skipped in spotting, the fire cloud, the heat rank and the eviction, and
`settleCell` keeping a hulk over a line state. Counters printed per match. Off, it gives `main`'s hashes on every
seed checked (the slice seed 1 run, `10cc8d939d4da23d`, and 22 seeds 590–611 against the stored base runs),
and on all 14 `simcli` reference runs (§4.3).

### 4.1 The slice, AI vs AI, 1,800 seeds
Base: `main` 58e228b's `simcli` (the stored runs of #1317, checked against 22 fresh seeds). On: the prototype with
`HULK=1` (every switch at the value in `wrecks.md` §10). Same seeds, same data. 95 % intervals are ±1.96·√(p(1−p)/n).

| Seeds | ADC wins of decided, base | on | Δ |
| --- | --- | --- | --- |
| 1–600 | 277 (46.2 %) | 263 (43.8 %) | −14 |
| 601–1200 | 275 (45.8 %) | 263 (43.8 %) | −12 |
| 1201–1800 | 286 (47.7 %) | 271 (45.2 %) | −15 |
| **1–1800** | **838 (46.6 % ± 2.3)** | **797 (44.3 % ± 2.3)** | **−41** |

No draws in either. 1,785 of 1,800 state hashes change (the 15 that hold had no vehicle loss); 529 winners change,
285 from ADC to EDP and 244 the other way (paired sign test z = (285 − 244)/√529 = 1.78, p ≈ 0.08). Median end 15.9
min on (15.8 base); mean dead ADC 54.3, EDP 50.4 (base 53.8, 51.2).

**Reading.** Hulks cost ADC about 2.3 points, the same on every set but not significant at 5 % on 1,800 seeds. It
puts ADC at the bottom edge of the lead's 44–52 % band (`slice.md` §9.10), two sets of three at 43.8 %. This page
pulls no balance lever (§4.4): S-HULK re-soaks the built rule on 1,800 seeds and, if ADC is under 44 % pooled, a
slice balance issue follows, as for #1010 and #1066.

### 4.2 Counters, per match (1,800 seeds, on)
| Counter | Mean | Max |
| --- | --- | --- |
| vehicles dead (of 8) | 5.28 | 8 |
| live vehicles immobilised (cold hulk under a live vehicle) | 0.61 | 6 |
| hulks that burned (brew-ups) | 0.97 | 5 |
| hulk cells placed | 22.3 (≈ 3.8 per hulk) | 47 |
| hulks with no free cell (§13 of `wrecks.md`) | 0.19 | 3 |
| rounds struck on a hulk cell | 0.76 | 8 |
| of which stopped by the armour rule and not by the block roll | 0.11 | 6 |
| halted squads evicted by heat | 0.05 | 4 |
| live vehicles standing in a newly placed footprint | 1.97 | 8 |
| largest Chebyshev distance of a hulk cell from its vehicle | 1.90 | 2 |

1,787 of 1,800 matches place at least one hulk. Of the man-seconds a man holds cover (rank ≥ 1, sampled once a
second), 2.8 % are within two cells of a cold hulk. A hulk is cover a few men use in most matches, not a new
centre of the fight; the armour rule matters about once in ten matches, the heat eviction once in twenty. Hulks
lie under fewer cells than the hull's area / 4 would give (3.8 against 5.35, the mean over the slice's four
classes mbt, ifv, apc and truck, one of each a side): the rest are cells skipped (`wrecks.md` §3.2: a feature, a
building, water) or already another hulk's; the prototype did not count the two apart.

### 4.3 Reference runs
`wrecks.md` §12 lists them. Movement, armed, demo, map 01, hold_wall, mortar duel, breach, crossing and crossing
way round (the 16th run, #1318, recorded after these runs were made; on, it gives its recorded `bad4e5e97d4e5ff4`)
lose no vehicle and hold; map 01 battle, smoke, AI vs AI, village garrison, slice and delegate move.

### 4.4 Ablations (seeds 1–600, on, one part off)
ADC wins of 600 decided (no draws); base 277, all on 263.

| Part off | Switch | ADC wins | Δ from all on |
| --- | --- | --- | --- |
| hulks under live immobilised vehicles | `HULK_IMMOB=0` | 259 (43.2 %) | −4 |
| the armour stop (heavy row's `block_pen` only) | `HULK_PEN=0` | 264 (44.0 %) | +1 |
| heat rank and eviction | `HULK_HEAT=-1` | 266 (44.3 %) | +3 |

No part brings ADC back toward the base: every row is within a few wins of all on, far inside the noise of 600
seeds (± 4.0 points, about ± 24 wins). The loss comes with the hulk cells themselves (cover, sight and movement
round the wrecks), not with a sub-rule that could be retuned alone. That is why `wrecks.md` §11 pulls no lever.

## 5. Choices made and rejected
- **A new cover class `armour`** for hulks (better than `heavy`): rejected. Every table keyed by cover class (cover,
  HE exposure, the HUD, every rank reader) would grow a row, and the player would have two "heavy"s to learn. The
  armour-threshold stop (§2) gets the realism where it shows (what goes through) with no new class.
- **Only dead vehicles:** rejected; an immobilised tank is the cover men use most in reality, and it costs one rule
  (own-hulk concealment, `wrecks.md` §4.5).
- **A knocked-out wreck catching fire later** (the presentation rolls 50 % today): rejected for the sim. The fate
  already says which vehicles burn (`brewed_up`); a second roll would add a draw and make a cold wreck turn into a
  furnace under the men using it. The presentation's roll goes instead (U-HULK).
- **Heat that damages:** rejected, fun first; heat moves men (rank 0 and eviction), it does not kill them.
- **Heat as a candidate filter only** (no rank change): rejected. A burning hull has opacity 1, so the cells behind
  it are "hidden" (rank 2) and a man already standing in one would stay there for the whole fire; the HUD would
  call him in cover. Rank 0 in the heat cells fixes both with one rule.
