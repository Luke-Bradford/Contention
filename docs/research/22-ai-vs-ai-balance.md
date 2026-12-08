# 22. AI vs AI on map 01: what decides the match, and which knobs move it (#231)

Background for `docs/design/opponent-ai.md` §14. Measured, not argued: every number below is a
`simcli` run. Build: `main` at e2a2d87 (commander #229, direct HE #239; take-cover #233 not merged yet).
Command, per seed N:

```
simcli --seed N --data data --map-file data/maps/greybox_01/map.json --scenario demo --ticks 36000 --ai 0,1
```

Player 0 is ADC (south), player 1 EDP (north). The soak was widened from the sim lane's seeds 1–10 to
**seeds 1–20**: with 10 seeds one flipped match moves a side's share by 10 points, which hid real effects
and invented false ones while tuning.

## 1. What happens (20 seeds, data as on main)
| Seed | Result | End tick | Dead ADC:EDP | Village | Top squad's kills / all kills |
| --- | --- | --- | --- | --- | --- |
| 1 | EDP, tickets | 19,400 | 23:12 | EDP @7,440 | 7/35 |
| 2 | ADC, annihilation | 6,066 | 11:39 | – | 18/50 |
| 3 | ADC, annihilation | 5,933 | 5:39 | – | 19/44 |
| 4 | EDP, tickets | 19,440 | 26:21 | EDP @7,442 | 9/47 |
| 5 | EDP, tickets | 20,120 | 26:20 | EDP @8,134 | 8/46 |
| 6 | ADC, annihilation | 7,253 | 5:39 | – | 25/44 |
| 7 | draw, time | 36,000 | 26:33 | – | 12/59 |
| 8 | ADC, annihilation | 7,263 | 3:39 | – | 23/42 |
| 9 | EDP, tickets | 20,120 | 39:30 | EDP @8,134 | 13/69 |
| 10 | ADC, annihilation | 8,915 | 20:39 | ADC @7,623 | 16/59 |
| 11 | EDP, tickets | 20,160 | 24:17 | EDP @8,182 | 8/41 |
| 12 | EDP, tickets | 20,920 | 33:23 | EDP @8,924 | 21/56 |
| 13 | ADC, annihilation | 5,546 | 14:39 | – | 24/53 |
| 14 | ADC, tickets | 19,680 | 16:34 | ADC @7,709 | 16/50 |
| 15 | EDP, tickets | 20,160 | 32:15 | EDP @8,174 | 16/47 |
| 16 | EDP, tickets | 20,960 | 26:23 | EDP @8,994 | 19/49 |
| 17 | ADC, annihilation | 5,884 | 22:39 | – | 25/61 |
| 18 | ADC, annihilation | 7,383 | 22:39 | – | 14/61 |
| 19 | ADC, annihilation | 7,266 | 4:39 | – | 24/43 |
| 20 | EDP, tickets | 19,320 | 27:13 | EDP @7,353 | 9/40 |

**Totals:** ADC 10, EDP 9, draw 1. Annihilations 9 (all ADC). Village taken in 11 matches (EDP 9, ADC 2);
it never changes hands twice. Highest single-squad kill share 0.57 (seed 6, ADC's MG team).

So the wins are even; the *shape* is lopsided: ADC wins by killing everything, EDP by taking the village
and bleeding ADC out, and no match has a second act.

## 2. Why (traced with per-kill logs: shooter, victim, positions, distance)
1. **One exchange decides the match, and the loser never attacks again.** Each side's whole attack group
   meets the other's in one firefight. The loser's line squads drop to `spent_frac` and get job `Spent`
   (§5.1), which they never leave: their men do not come back (no reinforcements in M1). With no `Attack`
   squads there is no plan, and supports and the tank go home too (§5.5). Seed 1: ADC's assault starts at
   tick ≈ 5,000, by 6,400 all three line squads are spent, and the whole force sits in the farm for the
   last 13,000 ticks while the bleed runs out.
2. **Two faction asymmetries in the data, and the map decides which one counts.**
   - *Tanks:* Ardent (`adc_mbt`, pen 26) kills Kordan (`edp_mbt`, front 20, hp 9) with one hit; Kordan's
     125 mm (pen 24) needs two on Ardent (front 24, hp 10). This is designed (`vehicles.md` §8, worked
     example). The two tanks see each other down the straight north–south road (MBT spot range 600 m ×
     signature 2.5 = 1,500 m, more than the map) and the Ardent wins **20 of 20** duels, 3.5 or 11 s into
     the match, at 910–960 m. EDP's AT team (`atgm_light`) kills the Ardent later in 8 of 20, at 430–550 m.
   - *Rifle squads:* EDP's squad carries a `gpmg_762` (900 m, suppression 6), ADC's an `lmg_556` (600 m,
     suppression 4). Between two stage lines (each `stage_m` = 200 m short of the village, so ≈ 400 m
     apart) the EDP squads win the exchange.
   Whether ADC's surviving tank and MG get a view of EDP's infantry crossing open ground (ADC wins by
   annihilation; seed 3: the tank, at its stage point from tick ≈ 800, kills one to three men with every reload at
   560–710 m, 11 men by tick 1,400) or the
   infantry meet across the village (EDP wins) depends mostly on the flank draw (§5.3).
3. **"ADC never takes the village"** is mostly a side effect of how it wins: it annihilates EDP before its
   own assault lands (in seeds 6, 8, 18 and 19 one ADC man was already in the village circle, meter 9–28 of
   600, when the match ended). When
   ADC loses the stage-line exchange it cannot attack again (finding 1). ADC did take it twice (10, 14).
4. **Two knobs never bind on map 01.** The Stage → Assault odds test (`groupMen ≥ assault_ratio ×
   known(Q)`) is always met at once, because defenders inside the village are rarely spotted (`known` ≈ 0),
   so `regroup_s` (30 s) alone decides when the assault goes. `aggression` (which sets `assault_ratio`) and
   `max_wait_s` therefore change nothing: at aggression 0.25 or 0.75 and at `max_wait_s` 20 or 90 the 20
   matches give the same win, annihilation, capture and top-kill-share totals as the defaults. (Aggression
   also sets `threat_cost_m` in target choice; with one neutral point and few contacts that never flips
   the target either.)

## 3. Ablation: knobs and candidate rules (seeds 1–20)
Data variants change one key of `ai.levels.normal` (or the scenario); rule variants were prototyped in a
scratch copy of simcore behind environment switches.

| Variant | ADC wins | EDP wins | Draws | Annihil. | Village: ADC / EDP | Both sides took it | Top kill share |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **main (baseline)** | 10 | 9 | 1 | 9 | 2 / 9 | 0 | 0.57 |
| `stage_m` 150 | 16 | 3 | 1 | 15 | 1 / 3 | 0 | 0.78 |
| `stage_m` 250 | 6 | 14 | 0 | 5 | 1 / 14 | 0 | 0.68 |
| `aggression` 0.25 (or 0.75) | 10 | 9 | 1 | 9 | 2 / 9 | 0 | 0.57 |
| `max_wait_s` 90 (or 20) | 10 | 9 | 1 | 9 | 2 / 9 | 0 | 0.57 |
| `regroup_s` 60 | 10 | 10 | 0 | 9 | 2 / 10 | 0 | 0.55 |
| `careful_within_m` 600 | 8 | 11 | 1 | 7 | 1 / 11 | 0 | 0.63 |
| `spent_frac` 0.2 | 10 | 9 | 1 | 10 | 2 / 9 | 0 | 0.67 |
| `vehicle_standoff_m` 300 | 11 | 8 | 1 | 11 | 2 / 8 | 0 | 0.57 |
| scenario: EDP gets `edp_heavy_mbt` (cost parity 1,410 vs 1,425) | 9 | 9 | 2 | 10 | 0 / 9 | 0 | 0.74 |
| scenario: both MBTs spawn at x 540 (village houses block the road sight line) | 11 | 8 | 1 | 11 | 1 / 8 | 0 | 0.82 |
| rule VLEASH: the tank follows the group's centroid until the first squad reaches the stage line | 17 | 3 | 0 | 15 | 2 / 3 | 0 | 0.48 |
| rule ALLIN: when P holds fewer points and has no fresh attack squad, spent squads attack again | 11 | 8 | 1 | 9 | 3 / 9 | 1 | 0.57 |
| rule ARRIVE: a careful halt more than 60 m short of the stage goal does not start the regroup clock | 10 | 9 | 1 | 9 | 2 / 9 | 0 | 0.57 |
| rule LOSSGO: a staging squad that loses a man short of its stage goal drops careful pace | 10 | 9 | 1 | 9 | 2 / 9 | 0 | 0.57 |

Readings:
- **`stage_m` is the balance lever** on this map: closer stage lines favour ADC (its 9-man squads and tank
  at short range), farther ones EDP (its GPMGs at long range). 200 m sits at the even point.
- No data variant and no prototyped rule gives a match where **both** sides take a point, except one ALLIN
  seed, at the cost of feeding 2–3 man remnants into the guns. A second act needs fresh men: reinforcements
  or retreat-and-refit, out of M1 (`opponent-ai.md` §10, `scenarios.md` §12).
- Moving or upgrading the EDP tank does not save it: a moving Kordan still meets the Ardent within 20 s,
  and the Bronya (front 26) still loses 9 of 10 at m = 0 because the Ardent is more accurate and faster
  firing. Tank parity would mean changing the factions, which is not this issue.
- VLEASH looks like the obvious fix for "the tank races ahead and camps", but it makes the tank arrive
  *with* the infantry, which makes the ADC combined arms stronger still (17 of 20).

## 4. What a real attacker does (why the tank at the stage point is right)
Doctrine for a deliberate attack splits the force into a **support-by-fire** element (tanks, machine
guns) that takes up a position overlooking the objective and suppresses it, and an **assault** element
that moves in under that fire (US ATP 3-21.8, *Infantry Platoon and Squad*, offensive operations). The commander's stage point
`S` with the MG team and the tank on it is that support-by-fire position, 200 m back from the objective,
and its killing infantry crossing open ground in front of it is what it is for. The real attacker's answer
is to approach through cover (EDP's wood_nw) or blind it (smoke, S2 #208), not to forbid it.

## 5. Dischargers: "when hit" against "AT soldier close" (#208, PR #294; ruling #291)
`opponent-ai.md` §7 v1 fired a vehicle's smoke dischargers on (a) "hp fell since the last think" or
(b) "a spotted enemy AT soldier within 400 m". The sim lane built both and ran T-AI-12 (seeds 1–20):

| Variant | ADC / EDP / draw | Village | Kill-share bound (≤ 2/3) |
| --- | --- | --- | --- |
| main at #294's base (no dischargers) | 9 / 9 / 2 (derived) | — | pass: T-AI-12 asserts it and is green in main's CI |
| (a) + (b), `stage_m` 200 | 9 / 9 / 2 | — | **fails** seeds 9 (32/44) and 14 (35/45) |
| (a) + (b), `stage_m` 150 | 13 / 5 / 2 | — | not reported (the sweep was judged on wins) |
| (a) + (b), `stage_m` 175 | 13 / 6 / 1 | — | not reported (the sweep was judged on wins) |
| (a) + (b), `stage_m` 225 | 12 / 8 / 0 | — | fails one seed |
| (a) + (b), `stage_m` 250 | 6 / 14 / 0 | — | fails one seed |
| **(b) only**, `stage_m` 200 | **8 / 9 / 3** | 11 | pass (top 0.57); only seed 17 differs from the base |

The base row is derived, not separately reported: PR #294 states that only seed 17 (an ADC win on the
base) changed under (b) only, so the base is (b)-only's 8 / 9 / 3 with that one draw back as an ADC win.
It differs from §1's 10 / 9 / 1 (measured on e2a2d87) because other merges moved main in between.
Draws are 20 minus the two win counts; PR #294 gave only wins for the `stage_m` sweep. The 150 and
175 runs fail the each-side-wins-7 bound (EDP 5 and 6). No `stage_m` passes every bound with (a) in.

Why (a) misfires: only ADC's Ardent ever smoked, in 13 of 20 matches at tick ≈ 80, after the Kordan's
first hit in the ≈ 950 m opening duel. No fresh contact, so T = 50 m ahead of its own hull: the screen
went up between the two tanks and blocked the Ardent's own next shot (seed 14), or the back-off pulled it
off its stage point while it was winning (seed 9). Under (b) only, seed 17's Ardent smoked twice at EDP's
AT team (398 m) and backed off: a draw on time instead of an ADC annihilation.

**Practice.** Armour doctrine treats contact with anti-tank weapons as a drill of its own (the tank
platoon's contact and action drills, ATP 3-20.15: orient on the threat, move to cover); the old
"Sagger drill" (AUSA) is a reaction to a seen missile launch at a known point. Both answer a located
AT threat, not a hit from a distant tank gun, where the gunnery exchange is decided in a few rounds and a
screen in front of your own gun mostly helps the enemy. That is the rule kept for M1. A refined hit
trigger (only ATGM hits, or hits from within 400 m) is written down as a candidate in `opponent-ai.md`
§7.1; it needs per-vehicle "last hit" state in the World and a re-run of T-AI-12.

## Sources
- AUSA, "An Ode to the Sagger Drill: Addressing the Modern Anti-Tank Guided Missile Problem Set",
  https://ausa.org/publications/ode-sagger-drill-addressing-modern-anti-tank-guided-missile-problem-set
- US Army ATP 3-20.15, *Tank Platoon* (2012), battle and action drills,
  https://irp.fas.org/doddir/army/atp3-20-15.pdf
- PR #294 (sim lane, #208): the (a) / (b) runs above, measured on the home server.
- `simcli` runs listed above; per-kill logs and the scratch switches (VLEASH, ALLIN, ARRIVE, LOSSGO) were in
  a scratch copy of simcore and are not in the repo (the measured outcomes are the record).
- US Army ATP 3-21.8, *Infantry Platoon and Squad* (2016): the attack's support-by-fire and assault
  elements.
- `docs/design/vehicles.md` §8 (penetration and the Ardent–Kordan worked example), `data/weapons.csv`,
  `data/units.csv`, `data/combat_rules.json` → `unit_classes` (spot range, signature).
