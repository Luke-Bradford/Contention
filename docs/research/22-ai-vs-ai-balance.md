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

## 6. A lone MBT on HE overwatch (#305, after map props #274)
With map 01's props (#274, not yet merged when measured), T-AI-12 bound 4 (no squad over 2/3 of a
match's kills) failed in seed 13 at every `stage_m` from 175 to 225 m. The lead's ruling (in #274): bound
4 allows at most 1 of the 20 seeds over 2/3. This section is the AI answer to the pattern.

**Measured on:** main at 92e175d (no simcore change since 826ebbf) plus the #274 props loader and map 01
props, from the sim-274 working tree on 2026-12-08, built in a scratch copy with environment switches
for each variant (not in the repo). Seeds 1–20 unless a row says 40. Every number below is measured in
that build; none is derived.

### 6.1 What happens
- The Ardent (ADC, squad 6) kills the Kordan at tick 71 or 221 from 909–962 m in 20 of 20 matches, then
  drives to ADC's stage point, about (659, 384), at its own speed and is there by tick ≈ 900. ADC's
  rifle squads get there 2–3 minutes later.
- From there it fires HE at EDP's squads walking to their own stage line, 415–700 m away: one round
  every 7.5 s (`cannon_120`, 8 a minute), 1–3 dead a round. Seed 13: EDP squad 8 loses all 8 men at
  (445, 915) between ticks 786 and 1,236 while walking at normal pace (mean suppression 1–16, never
  pinned); squads 9, 10 and 7 die the same way on or near their stage line, 414–457 m from it (all but
  four of those kills are the tank's; the rest are ADC's MG team and a rifle squad).
- EDP's only answer is its AT team. It has the tank spotted by its side from tick 800 and is on `Engage`,
  but it is still walking from its start zone and has no line of sight of its own (one shot in 1,500
  ticks). When it reaches its stage point alive it kills the Ardent from 426–484 m (7 of 20 matches, at
  tick ≈ 2,300). In seed 13 an ADC MG team kills two of its men from 809 m and the tank the third.
- The tank sits just south of `wall_east_field` (y = 440), so EDP fire from the north crosses the wall.
- Seeds over 2/3 at each `stage_m`: 175: three (9, 10, 12); 200: one (13, 33 of 39 = 0.85); 225: three
  (2, 10, 13). Over seeds 1–40 at 200: only seed 13.

### 6.2 Variants (each a scratch switch on the commander)
| Variant | ADC / EDP / draw | Village captured | Top share | Seeds > 2/3 |
| --- | --- | --- | --- | --- |
| main + props, `stage_m` 200 | 9 / 11 / 0 | 12 | 0.85 | 1 |
| **A1** AT team at careful pace while an enemy vehicle contact is fresh | 12 / 8 / 0 | ≥ 8 | 0.82 | not counted |
| **A2** AT team always careful | 12 / 8 / 0 | ≥ 8 | 0.94 | not counted |
| **A3** AT team halts where it is (and engages) once an enemy vehicle contact is fresh | 12 / 8 / 0 | ≥ 8 | 0.85 | not counted |
| **A4** AT team at fast pace while a vehicle contact is fresh | 12 / 8 / 0 | ≥ 8 | 0.92 | not counted |
| **I1** stage squads careful while a fresh vehicle contact is within 800 m of their goal | 10 / 10 / 0 | ≥ 10 | 0.78 | not counted |
| **I2** as I1 at fast pace (800 m or 1,200 m) | 14 / 5 / 1 | ≥ 5 | 0.69 | not counted |
| **S1** a squad shot at since the last think whose threat lies within 14° of a fresh vehicle contact throws smoke 20 m toward it (S2: and rests 15 s) | 11 / 9 / 0 | ≥ 9 | 0.90 (S2: 0.85) | not counted |
| **W** a vehicle contact counts as 4, 8 or 16 men in `known()` | 9 / 11 / 0 | 12 | 0.85 | 1 |
| **L1** (§3's VLEASH) the vehicle's goal is the group centroid until the first group squad reaches its stage goal | 13 / 5 / 2 | ≥ 5 | 0.47 | 0 |
| **L2** the vehicle's goal is 100 m ahead of the group centroid toward S until then | 9 / 10 / 1 | ≥ 10 | 0.66 | 0 |
| **L3, chosen:** the vehicle gets no goal until then (it holds where it is) | **7 / 12 / 1** | **14** | **0.47** | **0** |

"Village captured" is the number of matches with a capture by either side where the run listed it; "≥ n"
rows give only the larger side's count (one side's captures; the other's may add). "Not counted" rows fail
on wins or share before the count matters.

Every AT-team and infantry variant made EDP worse: the 7 matches where its AT team kills the Ardent come
from reaching the stage point, and any change to how it gets there loses some of them. Smoke grenades
(8 m cloud, 20 m out) do not hide a squad that keeps walking from a gun 500 m away. W changes nothing: the
target is picked at tick 20, before any contact exists.

L3 across `stage_m` (seeds 1–20, then 1–40):

| `stage_m` | 1–20: ADC / EDP / draw | top share | 1–40: ADC / EDP / draw | top share |
| --- | --- | --- | --- | --- |
| 165 | 12 / 7 / 1 | 0.36 | | |
| 170 | 7 / 11 / 2 | 0.40 | | |
| 175 | 10 / 9 / 1 | 0.48 | 23 / 15 / 2 | 0.56 |
| 180 | 5 / 13 / 2 | 0.44 | | |
| 185 | 7 / 13 / 0 | 0.36 | | |
| 190 | 8 / 9 / 3 (village 9) | 0.44 | 16 / 18 / 6 | 0.44 |
| 200 | 7 / 12 / 1 (village 14) | 0.47 | 14 / 22 / 4 | 0.47 |
| 225 | 12 / 8 / 0 | 0.71 | 28 / 12 / 0 | 0.71 |
| main + props, 200 (no L3) | 9 / 11 / 0 | 0.85 | 22 / 16 / 2 | 0.85 |
| main + props, 175 (no L3) | | | 29 / 9 / 2 | 0.85 |

The 20-seed win split swings by 5 matches between neighbouring `stage_m` values, so it is mostly noise;
the 40-seed runs show the trend: L3 moves about 8 of 40 matches from ADC to EDP at 200, and 190 puts it
back near even. The top share is at most 0.48 from 165 to 200 m in every run, against 0.85 without L3.

### 6.3 Why L3 is realistic
A tank alone in front of its infantry is the textbook way to lose it to anti-tank teams; in an infantry
attack the tanks join the support-by-fire element, which moves into position as the assault element closes
on the objective (ATP 3-21.8, support by fire; ATP 3-20.15, tank platoon in support of infantry). Holding
the tank in its start area, still engaging what it sees from there (the opening duel is unchanged), and
moving it up when the first squad is on the stage line is that drill. VLEASH (L1) drags the tank across
the open field beside the riflemen, which made ADC stronger, not weaker. **Fun:** the opponent's tank no
longer runs up the kills alone for two minutes before its infantry show up; it arrives with the attack, as
the player would expect, and its arrival is a readable signal that the assault is coming.

Not chosen, and why (also in `opponent-ai.md` §14.4):
- **Staging out of HE reach:** `cannon_120` reaches 3,000 m, three times map 01's width; dead ground or
  cover needs terrain analysis, which M1 does not have (`opponent-ai.md` §10).
- **Smoke from mortars on the tank:** the demo forces have no mortars, so this cannot help on map 01; the
  mortar-smoke rule already queued in §7 is the general answer in a scenario that has them.

## 7. The second wave: who attacks after the first exchange (#337, slice)
### 7.1 What happens
`slice.md` §9.1 found that the first side with about 10 men near the village keeps it, and §14.1 above that a
match is one exchange. On the slice that leaves the last 8 minutes empty: 96 of 100 matches on main `f1a4942`
end with 5 minutes or more without a kill. A per-think trace of both commanders' jobs (`simcli` patched to
print each squad's job and living men every 60 s) shows why: after the village fight every fresh line squad
is a holder (`Hold`, one per owned point) and the rest are `Spent`; the attack group is empty, so no plan is
made, and the teams, vehicles and remnants wait with it. Seed 1: ADC keeps a 9-man squad on the farm, two MG
teams, a mortar and the Warden from tick 12,000 to 21,600 while it bleeds out.

At the last kill of seeds 1–30 the side that goes on to lose has, in about half the matches, a holder of 8–9
men plus teams; in the rest only 1–2-man remnants, a mortar and vehicles. So two different things are needed:
a counter-attack while the losing side still has a squad, and an end for matches where it has none.

### 7.2 Variants (scratch switches on the commander, seeds 1–100, slice)
Measured in order, each against main (45 / 55; no kill in the last 5 minutes of 96 matches, nothing at all
in the last 5 minutes of 92). Items 1–2 were measured before the quiet-tail measure existed, so they give
ADC / EDP wins and no-kill tails:
1. **Losing side only** (fewer points): `min_squads_enemy_point` 1 (46 / 54, 96), releasing unthreatened
   holders (48 / 52, 94), both (49 / 51, 91), both plus spent squads with ≥ 2 men (46 / 54, 94) or plus MG
   teams (52 / 48, 91). The side behind attacks once, loses the squad, and the tail is back.
2. **Both sides, whenever the enemy owns a point** (the same parts in four mixes): 45–58 ADC wins, no-kill
   tails 73–89. Better, but the side
   *ahead* was the one that could end the match.
3. **Split by standing** (the chosen shape): behind → holders and one-squad raids; ahead → the same plus
   rested remnants. Each half alone and the full ablation: `opponent-ai.md` §14.6. The press alone ends the
   empty tails without moving the wins; the counter-attack alone makes the village change hands again.
   Together: 53 / 47, quiet tails 28.
4. **Remnants of the side behind attacking** (ALLIN of §3 again): with 1 man or more, 66 / 34 together with
   the press (the losing side's remnants keep the match alive and ADC's 9-man squads leave bigger
   remnants); with 2 or more, no gain over the chosen rule. Rejected.
5. **Even counts** (1–1): as ahead for both, 58 / 42 and both sides strip their points in the opening;
   "even with a neutral point left", 39 / 61 for the same reason; the same only while the attack group is
   empty, 51 / 49 and 6 fewer quiet tails, within noise. Left for a follow-up.
6. **Guards leave home points** (demo only; the slice has none): demo 57 / 31 / 12 on 100 seeds against 46 /
   42 / 12, median end 10:43. A different demo; rejected.

The quiet-tail measure is the end of the match minus the latest of: the last `Kill`, the last capture or
neutralisation, the last tick either commander had a plan. The no-kill measure (end minus last `Kill`) also
counts matches where a side is walking to an empty point, which is not idle.

### 7.3 Why it is realistic
Commit the reserve to restore the position, or to exploit success: a defender that has lost a key position
counter-attacks with whatever it can spare, and the side that has won it exploits (ADP 3-90 *Offense and
Defense*, 2019: counterattack, exploitation). **Economy of force** (FM 3-0, principles of war): minimum
combat power on secondary efforts, here a point where no enemy has been seen. A real commander would leave
a picket rather than nothing; the AI leaves nothing but names a holder again the moment it sees enemies
within 150 m of the point, which is the player's opening to raid it unseen. **Fun:** the side behind gets a
comeback window, and the side ahead ends the match instead of waiting out the ticket clock.

## 8. The stalemate: 1–1 with a neutral point (#348, slice and demo)
With the second wave built (#347), 13 slice matches in 100 still run to 30:00 and the demo has 12 draws in
100: 1–1 on points, a point neutral, and neither commander moves, because §5.6 did nothing at even standing.
Per-think job traces (slice, tick 19,300): in 7 both sides have a 4–9 man holder on their near point, in 5
only one does (the other has no line squad of 2 or more men: a mortar, teams, vehicles, 1-man remnants), in
1 there are only 2-man remnants on one side. On the demo the
side with men left has its home `Guard` and 2–3 man remnants.

**Variants** (scratch switches on #347's commander, seeds 1–100; full tables in `opponent-ai.md` §14.7):
a match-time clock (8, 10, 12, 15 minutes) or a quiet clock (3 or 5 minutes since the last owner change),
each with and without the remnant press, and for both sides or only the side with fewer or equal tickets.
The 10-minute clock with the press, both sides, ends every slice stalemate (13 → 0) and 9 of the 12 demo
draws, with the win split unchanged (slice 52 / 48, demo 51 / 46 / 3). Earlier (8 minutes) strips points
during the opening race; later only waits longer; the quiet clock needs new hashed state for no gain; a
ticket condition changes nothing measurable.

**Realism, honestly.** No doctrine says "attack at minute 10". What doctrine does say is that a force holds
the initiative by acting, not waiting: the principle of the offensive is to seize, retain and exploit the
initiative (FM 3-0, appendix A), and an objective left open while the enemy has stopped contesting it is
there to be taken. The clock stands for "the lull has lasted long enough to be noticed"; a human commander
would notice sooner or later depending on what he can see. **Fun first:** 15–22 minutes of nothing at the
end of a 30-minute match reads to the player as a broken AI, and a 1–1 standing with a point open is
exactly when the player most wants an opponent who tries something.

## Sources
- US Army ADP 3-90, *Offense and Defense* (2019): counterattack, exploitation.
- US Army FM 3-0, *Operations* (2017), appendix A: the principles of war (economy of force; the offensive:
  seize, retain and exploit the initiative).
- AUSA, "An Ode to the Sagger Drill: Addressing the Modern Anti-Tank Guided Missile Problem Set",
  https://ausa.org/publications/ode-sagger-drill-addressing-modern-anti-tank-guided-missile-problem-set
- US Army ATP 3-20.15, *Tank Platoon* (2012), battle and action drills,
  https://irp.fas.org/doddir/army/atp3-20-15.pdf
- PR #294 (sim lane, #208): the (a) / (b) runs above, measured on the home server.
- `simcli` runs listed above; per-kill logs and the scratch switches (VLEASH, ALLIN, ARRIVE, LOSSGO; for
  §6 A1–A4, I1–I2, S1–S2, W, L1–L3 and a per-tick AT-team trace) were in a scratch copy of simcore and are
  not in the repo (the measured outcomes are the record).
- US Army ATP 3-21.8, *Infantry Platoon and Squad* (2016): the attack's support-by-fire and assault
  elements.
- `docs/design/vehicles.md` §8 (penetration and the Ardent–Kordan worked example), `data/weapons.csv`,
  `data/units.csv`, `data/combat_rules.json` → `unit_classes` (spot range, signature).
