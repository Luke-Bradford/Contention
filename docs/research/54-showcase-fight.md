# Showcase fight: realism notes, variants and measurements (#1320)

Backs `docs/design/showcase.md`. Every number here is a simcli run, AI against AI (`--ai 0,1`), through a scratch
counter harness outside the repo (§3). The shipped scenario was measured on `main` at eb4529c1 (the merge of #1349);
the variants of §5 on `main` at 0831c1ab (the merge of #1338), and the shipped scenario gives the same 40 final hashes
on both. Nothing here is a playtest.

## 1. What the PO asked for
ADR-0013 (#1315) judges work by what the PO asked for: fun, demolition and destruction, seeing shots and impacts,
explosions that really change vehicles and buildings, and tight squads using terrain and wrecks for cover. #1320 asks
for one fight where all of that happens in a few minutes, filmed after every change and played by the PO. The lead's
notes from the crossing plans (#1318, issue comment) set three constraints: no win without contact (the objective is
the defended ground), no fight decided by one roll (several weapons and positions on each side), and starts close
enough for a flank inside the fight's length (careful pace is 1.1 m/s).

## 2. Realism notes
- **The platoon attack.** Infantry doctrine splits an attack on a position into a support-by-fire element, an
  assault element and, where there is an obstacle, a breach, and breaches by *suppress, obscure, secure, reduce,
  assault* (US Army ATP 3-21.8, *Infantry Platoon and Squad*, the breaching fundamentals). The showcase gives the
  attacker each piece: the tank and the mortar suppress, smoke obscures, the rifle squads secure and assault, the
  engineers reduce (breach charges). The commander AI does not order the steps in that sequence (showcase.md §6);
  the pieces are there for the player.
- **Odds.** Planning rules of thumb ask an attacker for about three to one at the point of attack, more in
  built-up areas. The showcase is about 1.3 to 1 in men (43 against 33) plus a tank against an APC, with the
  defenders walking in, not dug in. **Fun first:** a fight both sides can win, so the film is not a foregone
  conclusion and the player has to use the tank, the mortar and smoke well.
- **The defender's reserve.** A defence keeps a reserve for a local counter-attack. Here the commander, ahead on
  points (`opponent-ai.md` §5.6), plans a counter-attack on the attacker's start line in the first minute: the MG and
  AT teams set off for its stage point, and the APC picks up the reserve (`transport.md` §12; aboard by 0:38 in all 40
  matches) and drives it south until an enemy is seen within 300 m, it arrives or the plan leaves its stage phase. It
  lets the reserve out by its own start in 20 matches, on the north road in 9 and in the village in 11 (trace of
  squads 9 and 12 every 50 ticks, stock simcli `--trace`). That is earlier and rasher than doctrine would have it.
  **Fun first:** it brings the APC into the tank's sight in the first two minutes, by its start, on the north road or
  in the village street; most vehicle kills of §4 come from it.
- **Houses and HE.** A 120 mm HE round or a heavy mortar bomb holes a brick wall and a few of them bring down a
  timber-floored upper storey (`destruction-v2.md` §6, research 46). The first storey of the fight falls at
  about 0:48, two tank rounds into the upper storey of the east point's house; that is the sim's rule as built
  (#848), not something this scenario sets.

## 3. Method
A copy of the worktree's `simcore` with one read-only header added to `simcli` (`showstat.h`, called after every
`World::step()`, printing one line to stderr at the end) and the shipped data. It reads `World::events()` and, every
20 ticks, a few public World reads; it changes nothing (the 40 final hashes equal stock simcli's). Seeds 1–40, 18,000
ticks, `--ai 0,1`. **Counting stops after the step whose events hold `MatchEnded`**: the sim keeps stepping after the
end and what happens then is not the fight. The counters are the five items' definitions of `showcase.md` §4; #1353
builds them into simcli, and its definitions are enough to rebuild them. The harness and its helper scripts (a
seed-range runner, the rate summary, a scenario-variant writer and a map of the 40 m prop clearance of `props.md` §4.2
around the village) are scratch files on the home server and are **not committed**; until #1353 merges, re-measuring
means rebuilding the counters from §4's definitions.

## 4. Results (shipped scenario, `main` at eb4529c1)
| item | seeds 1–20 | seeds 21–40 | 1–40 | median time | range |
| --- | --- | --- | --- | --- | --- |
| 1 wall holed and a storey or building down | 16 | 19 | 35 | 0:49 | 0:47–3:27 |
| 2 vehicle knocked out | 18 | 19 | 37 | 1:19 | 0:53–6:47 |
| 2′ … and 5 or more men within 20 m of its wreck | 11 | 13 | 24 | 1:05 | 0:55–2:29 |
| 3 both sides firing in 6 or more 10 s windows | 20 | 20 | 40 | 0:33 | 0:32–0:36 |
| 4 two attacking squads into cover after 100 m | 18 | 13 | 31 | 3:28 | 1:46–5:43 |
| 5 smoke | 20 | 19 | 39 | 1:07 | 0:44–4:23 |
| all five (2 without 2′) | 13 | 11 | 24 | 3:35 | 1:46–6:47 |

The time of an item is the tick it was first met (item 2′: the knock-out; item 3: the first shared window; item 4: the
second squad into cover); "all five" is the latest of the five. One attacking squad into cover (item 4 with one
squad): 37 of 40. Both-side windows per match: median 18 (3 minutes), fewest 11.

**Match.** ADC 28, EDP 12 (seeds 1–20: 12–8; 21–40: 16–4). Ends: annihilation 19, tickets 18, time 3; median end
6:40 (2:58–10:00). First shot 0:31–0:34, last shot median 4:05. ADC took no house point in 26 matches, one in 8,
both in 6: most ADC wins are by killing every EDP soldier, most EDP wins by ADC's tickets running out at 6:40. Dead,
mean: ADC 21.1 of 44 (43 men and the tank), EDP 33.5 (33 men, the APC and its bailed-out crew).

**Who did it.** Walls and storeys: the tank's 120 mm HE in 40 matches, the guided mortar in 17; a breach charge hit a
house in 3, a grenade went in a window in 1, no ram. The first storey to fall is building 7's upper storey
(`village_house_4`, on the east point) in 31 of the 35, building 4's (`village_house_2`, west point) in the other 4.
Buildings set on fire: 12 matches. Vehicle kills (38 in 37 matches): Ardent's gun on the Sevrin 32, EDP's AT rocket on
the Ardent 4, the guided mortar on the Sevrin 2. Wrecks: 19 in the village, 13 north of it (the Sevrin shot at 390–520
m on the north road or by its start), 6 in the south field. Smoke: ADC's tank dischargers (the commander's rule for an
EDP AT soldier seen within 400 m, `opponent-ai.md` §7, or the crew's missile reflex) in 33, grenade smoke of pinned
squads in 36 (EDP's in 26); no mortar smoke (ADC's guided mortar has no smoke shell in `smoke.shells`).

**Per seed** (times in seconds of match time; – never; KO = the first vehicle knocked out; windows = 10 s windows with
shots from both sides; cover = first attacking squad into cover after 100 m, squads that did; 2nd = the second squad
(item 4's time); men = foot soldiers within 20 m of a wreck at some 1 s sample):

| seed | result | end s | hole | storey | KO | fire | windows | cover (squads) | 2nd | smoke | men ≤ 20 m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | EDP time | 600 | 40 | 48 | 90 APC | 34 | 23 | 99 (4) | 106 | 55 | 24 |
| 2 | ADC tickets | 590 | 49 | 143 | 56 APC | 33 | 18 | 153 (4) | 220 | 77 | 8 |
| 3 | ADC tickets | 516 | 40 | – | 101 APC | 33 | 16 | 215 (4) | 217 | 122 | 30 |
| 4 | EDP tickets | 400 | 40 | 48 | 53 Ardent | 33 | 17 | 112 (3) | 130 | 91 | 2 |
| 5 | EDP tickets | 400 | 40 | 48 | 238 APC | 34 | 21 | 130 (4) | 146 | 55 | 0 |
| 6 | ADC annihilation | 408 | 40 | 47 | 407 APC | 34 | 33 | 227 (4) | 239 | 57 | 2 |
| 7 | ADC time | 600 | 40 | 48 | 80 APC | 33 | 15 | 213 (4) | 221 | 61 | 20 |
| 8 | ADC annihilation | 260 | 41 | – | 133 APC | 33 | 21 | 100 (3) | 124 | 50 | 2 |
| 9 | EDP tickets | 400 | 43 | – | 68 APC | 33 | 18 | 173 (4) | 176 | 69 | 7 |
| 10 | ADC annihilation | 210 | 40 | 50 | 65 APC | 33 | 13 | – (0) | – | 71 | 9 |
| 11 | EDP tickets | 400 | 40 | 71 | – | 34 | 11 | 132 (3) | 134 | 55 | 0 |
| 12 | EDP tickets | 400 | 40 | – | – | 32 | 24 | 215 (4) | 216 | 67 | 0 |
| 13 | ADC annihilation | 239 | 40 | 110 | 59 APC | 33 | 17 | 81 (3) | 180 | 142 | 8 |
| 14 | ADC annihilation | 215 | 40 | 48 | 56 APC | 33 | 13 | 206 (2) | 208 | 71 | 3 |
| 15 | EDP time | 600 | 39 | 49 | 106 Ardent | 33 | 40 | 222 (4) | 241 | 69 | 34 |
| 16 | ADC annihilation | 225 | 40 | 48 | 126 APC | 34 | 15 | 108 (2) | 168 | 61 | 1 |
| 17 | ADC annihilation | 203 | 40 | 50 | 58 APC | 33 | 13 | – (0) | – | 71 | 9 |
| 18 | ADC annihilation | 252 | 40 | 48 | 249 APC | 33 | 21 | 239 (2) | 240 | 61 | 1 |
| 19 | ADC annihilation | 314 | 40 | 207 | 56 APC | 34 | 25 | 106 (4) | 125 | 57 | 7 |
| 20 | EDP tickets | 400 | 40 | 48 | 146 APC | 34 | 20 | 116 (4) | 138 | 55 | 5 |
| 21 | EDP tickets | 400 | 39 | 49 | 65 APC | 33 | 20 | 278 (4) | 343 | 71 | 9 |
| 22 | ADC annihilation | 178 | 43 | 50 | 59 APC | 34 | 13 | 111 (1) | – | 59 | 9 |
| 23 | ADC annihilation | 217 | 42 | 50 | 65 APC | 33 | 17 | 160 (1) | – | 71 | 7 |
| 24 | ADC tickets | 446 | 39 | 49 | 57 APC | 33 | 17 | 210 (4) | 213 | 69 | 10 |
| 25 | ADC annihilation | 247 | 111 | 119 | 244 APC | 32 | 19 | 240 (1) | – | 44 | 2 |
| 26 | ADC tickets | 422 | 40 | 48 | – | 35 | 32 | 203 (4) | 203 | 63 | 0 |
| 27 | ADC annihilation | 289 | 39 | 47 | 257 APC | 36 | 19 | 109 (3) | 186 | 63 | 2 |
| 28 | ADC tickets | 564 | 40 | 47 | 60 Ardent | 34 | 32 | 230 (4) | 230 | 263 | 3 |
| 29 | EDP tickets | 400 | 42 | 160 | 149 APC | 34 | 20 | 166 (3) | 171 | 71 | 9 |
| 30 | ADC annihilation | 205 | 40 | 47 | 91 APC | 34 | 12 | 132 (1) | – | 55 | 27 |
| 31 | ADC annihilation | 348 | 40 | 48 | 55 APC | 32 | 20 | 219 (4) | 228 | 136 | 42 |
| 32 | ADC tickets | 522 | 39 | 49 | 56 APC | 33 | 13 | 133 (4) | 210 | 77 | 7 |
| 33 | ADC tickets | 546 | 40 | – | 146 APC | 34 | 15 | 181 (4) | 227 | 77 | 17 |
| 34 | EDP tickets | 400 | 40 | 48 | 273 APC | 33 | 22 | 118 (4) | 125 | 55 | 4 |
| 35 | ADC annihilation | 210 | 39 | 49 | 79 APC | 32 | 15 | 183 (1) | – | 69 | 1 |
| 36 | ADC annihilation | 223 | 42 | 131 | 112 APC | 33 | 15 | 210 (4) | 216 | 48 | 23 |
| 37 | ADC annihilation | 211 | 41 | 51 | 66 APC | 33 | 18 | 211 (1) | – | – | 8 |
| 38 | ADC annihilation | 199 | 40 | 49 | 57 APC | 32 | 17 | – (0) | – | 65 | 3 |
| 39 | ADC tickets | 530 | 39 | 49 | 56 APC | 33 | 14 | 123 (4) | 214 | 77 | 6 |
| 40 | EDP tickets | 400 | 42 | 51 | 131 APC | 33 | 22 | 111 (4) | 118 | 57 | 10 |

Seed 1 in raw ticks (the literals #1353's test can check, 12,000 ticks): hole 809, storey 967, KO 1809, fire 680,
windows 23, cover 1980 (4 squads), second squad 2120, smoke 1101, men 24.

## 5. Variants (how the shipped scenario was found)
**First drafts (refused).** The first drafts put EDP inside the village. Every item came in 19–20 of 20, but the
fight started on tick 1 (ADC's start was in sight down the road gap and over the hedge), and the validator refuses
any force within 40 m of a prop (`props.md` §4.2): the village is full of cars, sheds, woodpiles and fences, so no
squad may start there. Those runs also counted past the match end; they are not comparable and not listed.

From then on, 40 seeds each, counted to the match end, on 0831c1ab. "Items" are §4's rows 1, 2, 3, 4, 5. The
variants were counted with an earlier item 1 (a storey down = `FloorLost` or `buildingState` ≥ 3, not ≥ 2); on the
shipped scenario both give the same 40 results (row F), while the other rows' item 1 may be a seed or two low:

| variant | change | items 1 / 2 / 3 / 4 / 5 | all five | ADC–EDP | end median |
| --- | --- | --- | --- | --- | --- |
| A | EDP spawns outside the village (west field, east of the orchard, north road), ADC squads at y 185–190 | 20 / 30 / 40 / 28 / 40 | 12 | 31–9 | 4:43 |
| B | A, ADC squads, engineers and tank 50 m further south (y 110–140) | 31 / 38 / 40 / 25 / 39 | 19 | 30–10 | 5:17 |
| C | A, 100 m further south (y 60–90) | 33 / 38 / 40 / 25 / 40 | 19 | 34–6 | 4:30 |
| D | B, the Sevrin east of the village (632, 530) | 38 / 31 / 40 / 35 / 40 | 25 | 36–4 | 4:44 |
| E | B, the Sevrin at (630, 560) | 32 / 38 / 40 / 30 / 39 | 22 | 35–5 | 4:48 |
| **F (shipped)** | **B, plus a second EDP MG team east of the village (625, 512)** | **35 / 37 / 40 / 31 / 39** | **24** | **28–12** | **6:40** |
| G | B, a Drovna IFV in place of the Sevrin | 36 / 32 / 40 / 23 / 40 | 16 | 22–18 | 6:40 |

- **Starting further back (A → B)** lets EDP's guards reach and garrison their houses before ADC's tank sees them,
  so the tank's first rounds hit garrisoned houses (item 1: 20 → 31) and EDP's counter-attack brings the Sevrin
  into the tank's sight (item 2: 30 → 38). Another 50 m (C) changes little and gives ADC more wins.
- **Where the Sevrin starts (D, E)** decides when it dies: from the north road (B) it drives the reserve down the road
  in the tank's view and dies at about 1:05; from the east it reaches the village and dies later or not at all (D:
  31).
- **The second MG team (F)** costs one match of all five against D but brings EDP from 4 wins in 40 to 12: a fight
  the defender can win. **Fun first:** the PO plays the attacker; an AI attacker that wins 9 in 10 would leave a
  human attacker nothing to beat.
- **An IFV (G)** balances best (22–18) but its 30 mm gun pins ADC's squads short of cover (item 4: 23) and only 16
  matches show all five.

## 6. Not measured
- **Men using a wreck as cover.** Hulks are not built (S-HULK #1335): a wreck is no cover in the sim yet, so row 2′
  counts men near it, not men behind it. Re-measure when #1335 merges.
- **A human attacker.** The player's version (`--ai 1`, the game's default) is not measured; the AI attacker's
  28–12 is the reference.
- **The film.** No Unreal frames were made here: the lead films with `tools/unreal/run_film.ps1` (#1321).
- **Weather.** The showcase is clear; fog or mist would cut the 300–500 m tank shots (`weather.md`).
