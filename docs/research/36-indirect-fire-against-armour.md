# 36 — Indirect fire against heavy armour: what mortars do to tanks (#530)

Background for `docs/design/vehicles.md` §11. Question from #530: in the slice, mortars destroyed 29 of
104 dead MBTs on seeds 1–100 (`vehicles.md` §10.4). Is that what the rules meant, what do real mortar
bombs do to a tank, and which data values decide it?

## 1. What the measurement showed
Runs on the home server, 2026-12-09: `simcli` built from main `bdc6a75`, with a log patch (scratch only,
§5) that prints every roof hit of an HE weapon on a vehicle and every vehicle death, with the vehicle's
state. Slice, AI vs AI, 36,000 ticks (`slice.md` §9 command), two disjoint sets: A = seeds 1–600,
B = seeds 601–1,200. Two MBTs a match, 2,400 in all.

| Measure | A | B | A + B |
| --- | --- | --- | --- |
| wins ADC / EDP / draw | 280 / 319 / 1 | 288 / 312 / 0 | 568 / 631 / 1 |
| MBTs dead | 585 | 579 | 1,164 |
| killed by `mortar_120_guided` (ADC's, at the Kordan) | 127 | 133 | 260 |
| killed by `mortar_120` (EDP's, at the Ardent) | 65 | 72 | 137 |
| **killed by mortars, share of dead MBTs** | **192 (32.8 %)** | **205 (35.4 %)** | **397 (34.1 %)** |
| killed by `cannon_120` / `cannon_125` / `autocannon_30` | 234 / 92 / 52 | 231 / 60 / 55 | 465 / 152 / 107 |
| killed by missiles and rockets (`atgm_command` / `atgm_light` / `at_rocket`) | 6 / 0 / 5 | 11 / 5 / 6 | 17 / 5 / 11 |
| killed by `hmg_127` | 4 | 6 | 10 |
| HE rounds launched, `mortar_120` / `mortar_120_guided` | 29,089 / 17,121 | 29,983 / 17,048 | 59,072 / 34,169 |

Mortars are the second killer of tanks after tank guns, and kill 12 times as many as every missile and
rocket together (397 against 33).

**Every roof hit, by the tank's state** (A + B). "Still" = speed 0 at the start of the tick, by how long
since its position last changed; "immobilised" = a `mobility` outcome earlier (`vehicles.md` §8.5).
"Aimed at the tank" = the round's mission point was within 5 m of the tank.

| Round | roof hits on MBTs | penetrated | killed | moving | still < 10 s | still 10–60 s | still > 60 s | immobilised | aimed at the tank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mortar_120` (pen 4, damage 8) on the Ardent (top 2, hp 10) | 379 | 270 (71 %) | 137 (36 %) | 19 | 6 | 62 | 236 | 56 | 329 (87 %) |
| `mortar_120_guided` (pen 6, damage 9) on the Kordan (top 2, hp 9) | 260 | 260 (100 %) | 260 (100 %) | 9 | 12 | 57 | 182 | 0 | 239 (92 %) |

**Which armour face:** always `top`. An indirect round never strikes another face
(`indirect-fire.md` §5.4; `World::blast` passes `ArmourTop`).

What this says:
- **The tanks were parked.** 593 of 639 roof hits (93 %) landed on a tank that had not moved for 10 s or
  more, or could not move. A moving tank is almost never hit (28 of 639): the rounds land where it was.
- **The tank was the target.** 568 of 639 hits (89 %) came from a mission whose point was the tank. The
  AI's mortar shells the remembered contact with the most men (`opponent-ai.md` §7); late in a match the
  contacts left are remnants and vehicles, and a tank counts as one man like any other.
- **The guided round never fails.** Pen 6 against top 2 is margin 4, so P = 1 (`vehicles.md` §8.3), and
  damage 9 is the Kordan's whole hp 9: every roof hit is a kill, whatever the outcome roll says. Observed,
  it lands within 3 m of its point 92 % of the time (§3). It kills an MBT more surely than the LT-2
  missile carried by the AT team beside it (pen 28, damage 8, top row: 35 % kills, `vehicles.md` §10.3),
  from 8 km, without a line of sight.
- **The plain bomb is not harmless either.** Pen 4 against top 2: P = 0.75, measured 71 %. Damage 8 leaves
  an Ardent 2 hp, so a second penetration always kills: 60 of the 137 kills were on a full-hp tank (the
  outcome roll), 77 on one already hit.

## 2. Real mortar bombs and tanks
Confidence is marked: **[sourced]** = a source below says it; **[inferred]** = my reading; no trial data
with numbers was found for 120 mm bombs on tank roofs, so the game numbers are game numbers.

- **Plain HE needs a direct hit, and a direct hit is rare.** Conventional wisdom for decades was that HE
  shells do little to tanks **[sourced: StrategyPage 2003]**. A US Army test series in 1988, reported in
  Field Artillery (2003), found the opposite for 155 mm: a direct hit with a point-detonating fuze
  destroyed the target vehicle, and near misses within about 30 m damaged tracks, road wheels, sights and
  antennas **[sourced, second hand: forum summaries of the article; the Armor School disputed the tests,
  per the Dupuy Institute]**. A 120 mm bomb carries about a third of a 155 mm shell's explosive
  **[from memory, not checked: about 3 kg against 7–11 kg]**.
- **What a 120 mm HE bomb does on a roof.** It bursts on the outer surface; turret and hull roofs of an
  MBT (roughly 20–70 mm) are thin beside the front but thick beside an IFV's or APC's roof (about
  10–25 mm) **[inferred from published armour layouts; `docs/research/15-vehicle-damage.md` §2 says only
  "the roof thinnest"]**. Expected result on an MBT: optics, antennas, the remote weapon station, engine
  deck grilles and stowage are wrecked, the crew is shaken; a kill needs luck (engine deck, an open hatch).
  On an APC or IFV the same hit breaks in. `docs/research/05-vehicles-air-logistics.md` §5.2 already states
  the game's intent: "a direct hit can kill light armour and crit MBTs".
- **Guided mortar bombs come in two kinds.** (a) Dedicated anti-armour rounds: Strix-class (Sweden),
  infrared terminal homing, a 120 mm full-calibre shaped charge striking the roof, made to kill MBTs
  **[sourced: manufacturer page, Wikipedia]**; Merlin (UK, millimetre-wave radar) and Bussard (Germany)
  were similar and never fielded widely **[sourced: Think Defence]**. (b) Precision HE: GPS or
  semi-active-laser guided bombs (the US 120 mm precision round, the Russian laser-guided 120 mm bomb):
  an ordinary HE warhead put within a few metres of a point somebody designates **[inferred from public
  descriptions; not searched in depth]**.
- **Which kind is the GM-120?** `indirect-fire.md` §3.3 already says: "on target from the first round when
  someone lases it, a plain mortar round when nobody does". That is kind (b): laser-guided HE. Its data
  said otherwise (pen 6 and damage 9 against the plain bomb's 4 and 8), with no source for the bigger
  numbers in `docs/research/18-indirect-fire.md`.

## 3. How often an aimed round is a roof hit
A round lands at P + a·u + b·v with `a = tri(s)`, `b = tri(s × 0.5)` (`indirect-fire.md` §3.4) and is a
roof hit when it is within `vehicle_hit_m` of the vehicle. For a round aimed exactly at a vehicle that
has not moved (numeric integration of the two triangular densities, `phit.py` in §5):

| Round | spread s | `vehicle_hit_m` | P(roof hit) |
| --- | --- | --- | --- |
| `mortar_120_guided`, point observed | 4 m | 3 m | 0.921 |
| `mortar_120`, ranged in | 15 m | 3 m | 0.191 |
| `mortar_81`, ranged in | 12 m | 2 m | 0.139 |
| `mortar_120` first round; guided round, nobody watching | 60 m | 3 m | 0.015 |

A 3 m circle is 28 m², about an MBT's plan area (roughly 3.5 m × 7 m plus the turret), so the hit
radius is honest for "the bomb landed on the tank". The spreads are the fun-first part
(`indirect-fire.md` §2). The guided round aimed 4 m off the tank still hits 26 % of the time, 6 m off
2.5 %: a tank that moves a hull length between rounds is safe from the round already in the air.

## 4. Levers measured
Main `bdc6a75`, sets A and B as in §1. Each variant is the base data with only the named cells changed
(the slice fields `adc_mbt` and `edp_mbt`, so only those two rows were edited for the ablation).

| Variant | wins ADC / EDP / draw, A | B | ADC of decided, A + B | MBTs dead, A + B | by mortars (plain + guided) | share |
| --- | --- | --- | --- | --- | --- | --- |
| base | 280 / 319 / 1 | 288 / 312 / 0 | 568 of 1,199 (47.4 %) | 1,164 | 397 (137 + 260) | 34.1 % |
| MBT `armour_top` 2 → 4 | 281 / 318 / 1 | 287 / 313 / 0 | 568 of 1,199 (47.4 %) | 1,067 | 270 (58 + 212) | 25.3 % |
| guided bomb `he_pen` 6 → 4, `damage` 9 → 8 | 274 / 325 / 1 | 275 / 325 / 0 | 549 of 1,199 (45.8 %) | 1,097 | 248 (147 + 101) | 22.6 % |
| **both** | 277 / 322 / 1 | 276 / 324 / 0 | 553 of 1,199 (46.1 %) | 995 | 93 (58 + 35) | **9.3 %** |

Per set, mortar share of dead MBTs: base 32.8 % / 35.4 %; armour 24.3 % / 26.3 %; guided bomb 21.8 % /
23.4 %; both 8.0 % / 10.7 %.

Roof hits with both changes (A + B): `mortar_120` 488 hits, 119 penetrations (24 %; the rule gives 0.25),
58 kills (12 % of hits); `mortar_120_guided` 344 hits, 94 penetrations (27 %), 35 kills (10 %).

Reading:
- **Each lever fixes one side's bomb.** Thicker roofs take the plain bomb from 0.75 to 0.25 a hit
  (137 → 58 kills) but the pen-6 guided bomb still gets 0.75 and still kills on every penetration by hp
  (212). Making the guided bomb the plain bomb with a seeker ends the sure kill (260 → 101) but leaves the
  plain bomb at 0.75. Both together: 93.
- **The win split does not move.** 47.4 % → 46.1 % of decided matches for ADC, 15 wins in 1,199, inside
  one standard deviation of a 1,200-seed reading (17 wins). Tanks dying to mortars was not what decided
  matches; the village race is (`slice.md` §9.8).
- **Tanks live longer and die to tanks.** 1,164 → 995 dead; with both changes `cannon_120` and
  `cannon_125` make 748 of the 995 kills (75 %).

**Chosen: both** (lead ruling, 2026-12-09), applied to every MBT row, not only the slice's two. The
final measurement on main `a8c5b09` (same seeds, after #97 moved the base to 547 / 652 / 1), what mortars
still do to tanks, the top-attack missile check and the 14 hashes: `vehicles.md` §11.5.

Levers considered and not measured:
- `vehicle_hit_m` 3 → 2 for the 120s: fewer hits on every vehicle (APCs and IFVs too), and the guided
  round would still kill on 70 % of rounds. It does not change what a hit does, which was the fault.
- The `top` outcome row (`vehicle_damage.outcomes.top`): shared with top-attack missiles, tuned in #367.
- Lower `he_pen` on the plain bombs instead of thicker MBT roofs: an IFV's roof is 2 like an MBT's was,
  so it would protect light armour as much as tanks. The roofs were the wrong number.

## 5. Scratch recipe
`D:\Contention\tools\scratch\design-530\`: `patch.py CHECKOUT TAG` copies a checkout's `simcore` and patches its
`simcli` to print a `d530` line (HE launches per weapon; `H` / `P` / `B` per roof hit or missile hit on
a vehicle with ticks since it moved, speed, immobilised, distance from the mission point, hp; `D` per
`VehicleDamaged`; `K` per vehicle death); `build.bat TAG`; `soak.py TAG NAME a-b [c=file.csv:row:col=v |
j=file.json:a.b=v]` runs a data variant and stores `runs_*.json`; `summ.py runs…` prints the tables;
`phit.py` the hit chances of §3; `hashes.sh BUILD DATA` the 14 reference runs. The patch reads events
and accessors only: the seed 1 slice hash of the patched build equals the stock one (`916c3a063d34960c`
on `bdc6a75`).

## Sources
- StrategyPage, "Murphy's Law: September 5, 2003" (HE shells and tanks, conventional wisdom and Iraq):
  https://www.strategypage.com/htmw/htmurph/articles/20030905.aspx
- The Dupuy Institute, "Artillery Effectiveness vs. Armor (Part 1)" (the 1988 tests and the Armor
  School's objections): https://dupuyinstitute.org/2018/10/15/artillery-effectiveness-vs-armor-part-1/
- Battlefront forum thread summarising the Field Artillery article "Who Says Dumb Artillery Rounds Can't
  Kill Armor?" (second hand; the article itself was not read):
  https://community.battlefront.com/topic/2180-does-tacops-accurately-reflect-the-lethality-of-modern-artillery/
- BAE Systems, Strix product page: https://www.baesystems.com/en/product/strix
- Wikipedia, "Bofors STRIX": https://en.wikipedia.org/wiki/Bofors_STRIX
- Think Defence, "Anti-Tank Mortar Bombs (Merlin, STRIX and Bussard)": https://www.thinkdefence.co.uk/?p=61668
