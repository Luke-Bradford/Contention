# 19. Smoke that blocks sight (#181)

Research behind `docs/design/combat.md` §6. Question: what are the few smoke rules that make smoke
feel right in a squad-level RTS (cross the open under a screen, blind a machine gun, break contact),
can be built deterministically on the 2 m gameplay grid, and fit M1 (2D LOS, one map of 1 km, no wind)?

## 1. Real numbers (and where they are bent)
| Fact | Real | Game | Source |
| --- | --- | --- | --- |
| Hand smoke grenade burn time | 50–90 s (US M18 coloured smoke; HC grenades similar) | 60 s total, of which the last 15 s thin out | Wikipedia "M18 smoke grenade"; FAS "M18 Colored Smoke Grenade"; Warrior Lodge (US Army description) |
| Hand smoke grenade build-up | a few seconds of fuze delay (~1–2 s), then several seconds to a usable cloud | 1 s throw + fuze, 4 s to full size | M18 fuze delay 0.7–2 s (FAS); cloud build-up is our estimate |
| Throwing range | ~30–35 m for a hand grenade | 30 m | US Army grenade training (common figure, FM 3-23.30) |
| Vehicle smoke dischargers | a salvo of 66–81 mm grenades makes a curtain some tens of metres in front of the vehicle within ~2–3 s; screens last tens of seconds to ~1.5 min (one US test: 37 s vs 87 s for two grenade types) | 3 clouds 26–30 m ahead, 2 s to full, 45 s | Army Guide L8 entry (cover in ~2 s); DTIC ADA474314 test report; manufacturers' vehicle smoke-system product pages (not named: ADR-0008) |
| Vehicle dischargers: loads | typically 2 × 4 to 2 × 6 tubes, i.e. one or two salvos before the crew reloads outside | 2 salvos per battle | Product pages above |
| 81 mm mortar smoke (red phosphorus, M819) | a three-round volley builds a screen; one listing gives 90–150 m by 30–40 m for 2–3 min | one round = a 32 m-wide cloud for 2 min; a smoke mission is 3 rounds | FAS "M819"; FAS *Weapon Systems* handbook; US Army FM 23-90 (via GlobalSecurity) |
| 120 mm mortar smoke | larger and longer than 81 mm | 40 m wide, 2.5 min | scaled from the 81 mm; no primary figure found |
| Inside a dense smoke cloud | visibility a few metres | you see the next cell (≤ 2–3 m) and nothing further | common description; the 2D model's 2 m cells set the floor |
| Thermal sights | see through ordinary (white / HC) smoke; multispectral (red phosphorus, IR-blocking) smoke defeats them | **all smoke blocks all sight in M1** | manufacturers' 81 mm IR-smoke and multispectral smoke product pages (not named: ADR-0008) |

Bent for fun, and called out in the design page:
- **No wind in M1.** Real smoke drifts downwind and stretches into a plume; ours is a disc that stays
  where it lands. A static disc is readable (what you see is what blocks), and the map has no weather yet.
- **A uniform disc**, not a plume with a thin edge: the presentation can draw it truthfully.
- **The grenade lands where you click** (no throw scatter): the player places a screen, not a dice roll.
- **No thermals.** Once optics differ per unit, a later issue gives sources a `blocks_thermal` flag and
  gives tanks thermal sights that see through plain smoke.

## 2. How other games do it
- **Company of Heroes** (Relic; *CoH 2/3*): smoke grenades and mortar/artillery smoke barrages; smoke
  blocks sight and reduces accuracy of fire through it. Lesson kept: smoke is a short, deliberate ability
  with a cooldown, and mortar smoke is a mode of the same barrage.
- **Close Combat** (Atomic Games): smoke rounds and grenades on a tile grid; smoke blocks LOS cell by cell
  and fades. Lesson kept: per-cell opacity on the same walk as terrain.
- **Combat Mission** (Battlefront): smoke with wind drift and thinning, vehicles' dischargers on a button,
  thermal sights that see through some smoke. Lessons left for later: wind and thermals.
- **Steel Division / WARNO** (Eugen): smoke barrages block sight for a fixed time as a big circle.
  Lesson kept: a disc with a fixed life is enough to be useful and easy to read.

## 3. Why these shapes
- **Opacity per metre, like forest:** the LOS walk already sums `opacity_per_m × ℓ` per cell for forest
  (`combat.md` §1.2). Smoke is the same term with a much higher rate (0.25 / m: 4 m blocks, against 50 m of
  forest), so it costs one extra read per cell and diagonals behave like forest.
- **Endpoint cells count half:** a man standing inside smoke must be hard to see and see little, but the
  built walk never counts A and B. Half of each end cell is the share of the ray inside that cell.
- **Max, not sum, where clouds overlap:** stacking grenades on one spot should not make a thicker wall
  than one grenade; it only makes it last longer and wider.
- **Integer radius in cells, centre snapped to a cell:** membership is `dx² + dy² ≤ r²` in integers, so
  every platform marks the same cells and tests can count them (49 cells at r = 4).
