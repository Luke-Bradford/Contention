# 17. Taking cover when a squad halts (#159)

Research and prototype behind `docs/design/formations.md` §11. Question from #131: in a 4,800-tick map 01
battle (410 shots) no shot met heavy cover, because nothing puts soldiers next to walls. What should a
halted squad do with the ground around it, cheaply and deterministically, so that position decides
fights (`combat.md` design aim)?

## 1. What real infantry and other games do
- **Doctrine.** Infantry manuals (for example US Army FM 3-21.8, *The Infantry Rifle Platoon and Squad*,
  on halts and security) tell soldiers at a halt to drop into the nearest covered and concealed position
  and orient on their sector, without waiting to be told where. The squad leader picks the area; each man
  picks his spot within it. That is the split we copy: the player picks the point, the soldier the cell.
- **Company of Heroes** (Relic, 2006): the player places the squad; members take the cover positions
  nearest their formation spots, and the cursor shows the cover quality (green / yellow / red) before the
  click. Jurney's squad formations (`docs/research/03-unit-ai-and-simulation.md` §3.2) already give us the
  formation part.
- **Close Combat** (Atomic Games, 1996 onwards): soldiers pick their own spots near the ordered point and
  react to fire by themselves; the player's orders set where the squad is. We keep the first half and, on
  the prototype's evidence (§3), leave moving under fire to the player (§11.6).

Common thread: cover-seeking is **local** (metres, not a search of the map), happens **when stopping**,
and never overrides the player's choice of area.

## 2. Prototype
The built simcore (main at 0c0a4e5) was copied to a scratch folder and a `seekCover()` was added to
`World` (not committed; the sim lane builds the real one from the spec). Switches selected each rule part.
Three test scenarios on map 01, all with `--advance-to` so that the defenders are already at the point,
halt within seconds, and the attackers (3 EDP rifle squads + MG from the north edge) walk into them:

| Scenario | Defenders (2 ADC rifle squads + MG) | What is near them |
| --- | --- | --- |
| `hold_wall` (shipped, `data/maps/greybox_01/`) | open ground at (620, 428), 12 m south of the east-field wall | stone wall (heavy cover, does not block sight) |
| hedge (scratch) | open ground at (370, 428), 12 m south of the west field's hedge | hedge (light cover; blocks sight beyond 4 m) |
| farm (scratch) | in the walled farmyard at (206, 385) | urban ground (light), farmhouse, barn, walls |

Numbers are sums over seeds 1–10, 9,600 ticks each. "Dead" = ADC soldiers killed; CH = `CoverHit` events.

## 3. Ablation (`radius_cells` 8)
| Variant | wall: dead / CH | hedge: dead / CH | farm: dead / CH |
| --- | --- | --- | --- |
| off (`radius_cells` 0, today) | 109 / 19 | 75 / 0 | 42 / 0 |
| **full rule (§11)** | **75 / 55** | **75 / 0** | **42 / 0** |
| without "hidden counts as rank 2" | 75 / 55 | 110 / 0 | 42 / 0 |
| without "a guessed threat keeps light cover" | 75 / 55 | 75 / 0 | 51 / 0 |
| without both (cover class only) | 75 / 55 | 110 / 0 | 76 / 0 |
| plus re-seek under fire, per man in the open (every 5 s at most) | 81 / 56 | 84 / 0 | 42 / 0 |
| plus re-seek under fire, whole squad (every 5 s at most) | 72 / 58 | 75 / 0 | 95 / 13 |

What each row says:
- **The rule works where it should:** beside a wall, losses fall by a third (109 → 75) and three times as
  many rounds stop in cover.
- **"Hidden" is needed:** without it, men 12 m behind a hedge (invisible to the enemy beyond it) walk up to
  the hedge for its light cover, come within its 4 m peek, are seen, and lose 35 more men.
- **"Guessed threat keeps light cover" is needed:** at the halt the farm defenders have not seen the enemy
  yet, so the threat is a guess along the heading. Without the rule they leave the urban yard (light) for
  walls facing the guessed direction, and the attack comes from another one.
- **Re-seeking under fire costs lives** in two of three scenarios (a man who gets up is seen, posture
  `moving`, and crosses open ground). The squad version wins 3 men at the wall and loses 53 at the farm.
  Left out (§11.6).
- The farm and hedge rows equal "off": the full rule moves nobody there, by design.

## 4. Radius (full rule, same seeds)
| `radius_cells` | wall dead / CH / men moved | #131 run (`demo`, advance 512,520): dead / CH / moved | `demo`, advance to the farm: dead / moved |
| --- | --- | --- | --- |
| 0 | 109 / 19 / 0 | 270 / 1 / 0 | 224 / 0 |
| 4 (8 m) | 111 / 48 / 63 | 268 / 1 / 6 | 230 / 17 |
| **8 (16 m)** | **75 / 55 / 134** | 270 / 1 / 14 | 223 / 28 |
| 12 (24 m) | 73 / 87 / 167 | 270 / 1 / 23 | 223 / 28 |

16 m is the knee: it reaches a wall a slot or two away (the wedge is 5 m per rank, `formations.md` §3) and
saves as many men as 24 m (75 vs 73 dead); 24 m stops more rounds in the wall but pulls men up to five
ranks' spacing from their slot, which would read as the squad dissolving. 8 m reaches only the men
nearest the wall (63 moved, no fewer dead).

**The #131 battle does not change** (counts identical at 4,800 ticks: 410 shots, 41 kills, 51 hits): it is
fought by squads advancing through open fields, which are moving and never halt beside cover. Taking cover
cannot fix that; it needs either a player (the game) or a scenario where someone holds ground, hence the
shipped `hold_wall` scenario for T-COV-12.

## 5. Cost
Average tick time with taking cover on was unchanged within noise on every run (wall 0.025–0.026 ms,
`demo` 0.027–0.028 ms per tick; Windows home server, Release). The search runs only on halts: 289
candidates per soldier, a 3-cell `coverAgainst` walk each, plus a line-of-sight walk for candidates that
are not already heavy. The "stop at the first rank-2 candidate in tie order" shortcut (§11.4) bounds the
worst case.

## 6. Found on the way (#145)
Reading the prototype's dumps of map 01 runs showed the breadcrumb flaw of `formations.md` §10.2 P2: with
the demo forces all ordered to the farm, at tick 4,000 a follower at (210.3, 340.9), outside the farm wall,
had its goal at (201, 63), the start of the leader's path, 278 m back: its slot fell inside the barn, so it
could walk straight to none of the recent waypoints. Filed as #174 with the snap-goal tie (P1).

## 7. The guessed threat and climbing over the cover (#219)
Found in #211: in hold_wall, a 4 m `Move` of the ADC Weapons Team (squad 2) south-west on tick 600 set its
heading south-west; with nobody spotted, §11.3's heading guess put Q 100 m *behind* the squad, the cells
north of the wall ranked 2 against it, and two men walked over the (foot-passable) wall to the enemy side.

**What real infantry and other games do.** A section that stops orients on the known enemy direction,
"the front", given by its orders, not on the bearing of its last bound (research §1). Men do
not climb a wall to shelter behind its far face from an enemy they have not seen. Two rule gaps:
1. the guess follows the last leg, however short (a step back, a shuffle, a path's final diagonal);
2. a feature cell on the straight walk is passable, so "behind the wall" can mean "over it".

**Options weighed.** G1: guess only after a long enough move, else keep the old `coverThreat` (needs a
new number and a memory of stale threats). G2: guess toward the nearest enemy start zone (scenario data
the player sees; no new numbers). C1: the walk to a cover cell visits no feature cell (no new data). C2: as
C1 but only for features that rank the target (more code, same result in every case found). Chosen: **G2
+ C1**.

**Prototype.** A scratch copy of simcore (`D:\Contention\tools\scratch\design-219`, env switches `C1`, `G2`; the
zones as rectangles, aiming at the rectangle's nearest point rather than the nearest cell centre, at most
1 m apart).

Repro (seed 1, tick 1,200; squad 2's three men; ADC men with a cover cell north of the wall, row ≥ 221;
ADC men at rank 2 of 21 alive):

| Variant | Squad 2 | North of wall | Rank 2 |
| --- | --- | --- | --- |
| before #219 | (611, 442.8) and (617, 442.8) on row 221; one on the wall cell | 2 | 14 |
| C1 only | (610.2, 434.2) and (616.9, 433.8), rank 0; one on the wall cell | 0 | 12 |
| G2 only | (609.1, 436.8) and (618.9, 436.8), rank 2; one on the wall cell | 0 | 15 |
| G2 + C1 | as G2 only | 0 | 15 |

Ten seeds (1–10), no extra order; sums. hold_wall, 9,600 ticks, advance to 620,428:

| Variant | ADC dead | EDP dead | Cover hits |
| --- | --- | --- | --- |
| before #219 | 75 | 270 | 55 |
| C1 only | 75 | 270 | 55 |
| G2 only | 72 | 270 | 72 |
| G2 + C1 | 72 | 270 | 72 |

The #131 run (`--scenario demo --advance-to 512,520`, 4,800 ticks) gives the same counts and hashes in
every variant over the same ten seeds: that fight is on the move and against spotted enemies, so neither
the guess nor the walk check is reached.

**Reading it.** G2 is the fix that matters: Q points at the enemy, so men take the near face of the wall
(+31 % cover hits, 3 fewer ADC dead in 10 battles). C1 never fires in plain battles (no man crossed a
feature there) but is the only thing that stops the crossing when the guess is still wrong: rule 4 (no
zones), an enemy behind the squad's own lines, or a Q from a stale `lastThreat`. It costs nothing (one
more ray walk only for a candidate that would win) and guards the rule "behind the wall, not over it" in
every case, so it stays although the ablation cannot measure it. Fun first: men who hop a wall toward the
enemy look broken whatever the numbers say.
