# 21. Garrisoning buildings (#201)

Research behind `docs/design/buildings.md`. Question from #201: village fights are about buildings, but
soldiers can only stand next to them. What should infantry inside a building be able to do, what should
it cost, and how do the existing rules (2D line of sight, directional cover, suppression, HE blast) carry
a garrison without a second combat model?

## 1. What real infantry do
- **Doctrine.** US Army urban-operations manuals (FM 90-10-1, then FM 3-06.11 *Combined Arms Operations
  in Urban Terrain*, now ATTP 3-06.11) treat a building as a strongpoint: a fire team or squad defends a
  small building, a platoon a large one. Soldiers fire from inside rooms, back from the window, from
  firing ports knocked through walls; upper floors give observation and fire over obstacles; the ground
  floor is the entry and the weak point. Defenders move between rooms to meet a threat from a new side.
- **Penetration.** FM 3-06.11 ch. 7: "most structural materials repel single 5.56-mm rounds", but
  sustained fire breaches them; 7.62 mm needs dozens of rounds to make a hole in a block-and-brick wall,
  and the .50 cal (12.7 mm) is named the most effective small arm against masonry (training figures:
  ~30 rounds of 7.62 for a 15 cm hole, ~25 rounds of .50 for a 25 cm hole in a 30 cm block wall with
  brick veneer; older FM 90-10 data: an M16A2 fails to penetrate a single brick layer at 45°). Sources
  conflict on exact counts; the shape is robust: rifles and GPMGs do not go through walls, the HMG does.
- **Getting in and out.** Entry is the dangerous moment: the squad bunches at a door and goes in one
  man at a time ("stack and enter"). Leaving under fire is the same in reverse. A few seconds for a squad,
  not tens of seconds.
- **HE.** Indirect HE that strikes a roof bursts in the top floor; rounds outside send fragments through
  windows only. Tank HE through a window or wall is the classic answer to a defended house (and why
  armies want direct-fire HE in towns).

## 2. What other games do
- **Company of Heroes** (Relic, 2006 onwards): right-click a building to garrison; whole squads, a fixed
  number of squads per building; each window lets one soldier fire, so firing arcs come from windows;
  garrisoned men take far less damage; grenades, flamethrowers, mortars and tank HE are the clearing tools;
  brick protects better than wood; larger buildings protect better against anti-garrison weapons.
  Community complaint: buildings that collapse from one shell (destruction too strong) and garrisons that
  are near-invulnerable to small arms (too strong): both ends to avoid.
- **Close Combat** (Atomic Games): buildings have floors; soldiers occupy positions inside with height for
  sight over walls and hedges; units move inside freely.
- **Steel Division / WARNO**: a town block is a cover zone with a capacity; infantry inside get a large
  protection bonus; HE and flamethrowers clear it. Simple and readable, but no windows or arcs.

Common thread: **whole-squad entry, a capacity per building, strong cover against small arms, HE and HMGs
as the answer, firing only from the sides that face the enemy.**

## 3. How it maps onto Contention's rules
- **Arcs without new geometry.** Put each man on a facade cell (a building cell with an outside
  neighbour). The built LOS walk never counts the shooter's or target's own cell, but every other building
  cell is opaque (`combat.md` §1.2). So a man on the east facade can see east and is hidden from the west
  by his own building. A corner cell sees two sides. Arcs are a consequence, not a table.
- **Upper floors see over hedges.** LOS is 2D. One flag, "either end is elevated", lets the ray ignore
  hedges and hulks (low obstacles) but not forest, buildings or smoke. The flag is symmetric, so the man
  who sees over the hedge can be seen over it: no one-way windows.
- **Cover.** One extra cover row (`garrison`) applied to every shot at a garrisoned man, from whatever
  direction LOS reaches him. Block pen 2 like a wall: rifles and the GPMG stop, the HMG (pen 3) and
  everything bigger goes through (§1).
- **HE.** A burst inside the building's cells hits the occupants harder than one outside; outside
  fragments mostly stop at the walls. Buildings are indestructible in M1 (no damage state, no rubble): the
  garrison is the target, not the house.
- **Breaking evicts.** A broken squad leaves the building and runs (the existing fall-back). This is the
  counterplay CoH lacks when garrisons are too strong: suppress with HMG and HE until the squad breaks,
  then it has to cross open ground.

## 4. Numbers and why
| Number | Value | Why |
| --- | --- | --- |
| floor height | 3.5 m | a storey with its floor slab; map 01's 7 m houses get 2 floors, the 12 m church 3, the 4 m shed 1 |
| max floors | 3 | map buildings are villages; a tower is not three times a house |
| floor area per soldier | 24 m² (40 before #667) | gives a 2-storey village house (a 12 × 8 m range with a wing, ≈ 140–180 m² footprint) 12–15 men: one rifle squad plus a gun team, which is the doctrine size and the CoH feel. 40 m² fitted map 01's first, oversized footprints (250–300 m²); `docs/research/38-village-building-massing.md` §4 |
| max capacity | 24 | two and a half squads in the church or the barn; more turns one building into the whole fight |
| door radius | 2.0 m | a man within one cell of the door cell's centre is at the door |
| door interval | 0.5 s | one man through the door every half second: a 9-man squad takes 4 s to get in, about the real time to stack and enter, and long enough that entering under fire is a risk |
| reslot interval | 5 s | men move between rooms to face a new threat; not instantly, not every tick |
| reslot hold | 2 s | a man who changes window does not fire on his way |
| elevated spot mult | 1.2 | an upper-floor observer sees a little further (looking down on crops); small, so a church is a good OP but does not see the whole map |
| garrison `hit_mult` | 0.4 | only head, shoulders and weapon show at a window, and he is back in a dark room (wall cover is 0.6) |
| garrison `block_chance` | 0.6 | more of the body is behind masonry than behind a 1.2 m wall (0.5) |
| garrison `block_pen` | 2 | §1: rifles and GPMG stop, HMG goes through |
| garrison `supp_mult` | 0.4 | walls around you are reassuring (wall 0.5) |
| garrison `recovery_mult` | 2.5 | men inside recover faster than behind a wall (2.0) |
| HE inside | 0.6 | a burst in the building: no lying flat away from it in a small room; less than the 1.0 of standing in the open because walls and floors split the fragments |
| HE outside | 0.15 | fragments through windows only; better than a wall's 0.4 × halted 0.6 = 0.24 |

Against a GPMG at 300 m (base hit chance 0.19), the chance per shot to hurt a man: open 0.19, behind a
wall 0.19 × 0.6 × 0.5 = 0.057, garrisoned 0.19 × 0.4 × 0.4 = **0.030**. Against the HMG (0.188): wall
0.113, garrisoned **0.075** (it goes through). Garrisons are about twice as safe as a wall against
rifles and MGs and only a third safer against the HMG: the HMG is the tool, HE the hammer.

**Fun first:** capacity is in soldiers (the units differ in size) and whole squads only; the door is any
outside cell next to the building (no door data in M1 maps); doors and windows are everywhere a facade
is. All three are simplifications for readability, said so in the design.

**Not prototyped.** Unlike #159 (taking cover), these rules add a state rather than tune a behaviour,
and their effect on the reference battle depends on scenarios that do not garrison yet. The sim issue asks
for a 10-seed run of a village scenario with and without the garrison to check that a garrison holds
longer against rifles and falls to HMG and mortar fire; numbers move after that, not before.

## Sources
- FM 3-06.11, *Combined Arms Operations in Urban Terrain*, ch. 7 (weapons effects):
  <https://www.theblackvault.com/documents/fm/fm30611/ch7.pdf>; ATTP 3-06.11 (successor):
  <https://irp.fas.org/doddir/army/attp3-06-11.pdf>
- FM 90-10-1 appendix B (weapons effects in built-up areas):
  <https://www.globalsecurity.org/military/library/policy/army/fm/90-10/90-10apb.htm>
- MOUT training programme (round counts for block and brick walls):
  <https://www.oocities.org/Pentagon/6453/moutpoi24.html>; StrategyPage on 5.56 against masonry:
  <https://www.strategypage.com/htmw/htinf/articles/20030627.aspx>
- Company of Heroes garrisons (windows, protection by building, clearing tools): Deadly Danger Dungeon,
  "Take some cover: garrisonable buildings"
  <https://deadlydangerdungeon.blogspot.com/2011/05/take-some-cover-garrisonable-buildings_18.html>;
  coh2.org forum threads <https://www.coh2.org/topic/7539/title/post/71178>,
  <https://www.coh2.org/topic/49741/title/post/496001>
