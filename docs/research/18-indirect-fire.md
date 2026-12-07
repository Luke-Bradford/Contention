# 18. HE and indirect fire (#180)

Research behind `docs/design/indirect-fire.md`. Question: what are the few rules that make mortars and
HE feel right in a squad-level RTS, can be built deterministically, and fit M1 (a 1 km grey-box map,
2D LOS, one weapon per soldier)?

## 1. Real numbers (and where they are bent)
| Fact | Real | Game | Source |
| --- | --- | --- | --- |
| 81 mm mortar sustained rate | 15–16 rounds/min (max ~30–33 for 2 min) | 15/min (`weapons.csv` as it is) | FAS M252 entry; US Army *Weapon Systems* 2012/2013 |
| 81 mm min / max range | ~80 m / ~5,700–5,900 m | 80 m / 5,000 m | FAS M252; Wikipedia "M252 mortar" |
| 81 mm "kill radius" | ~35 m quoted for the HE round (a casualty-producing radius, not "everyone dies") | full effect 3 m, falloff to 0 at 18 m, suppression to 35 m | FAS M821; Wikipedia "M252 mortar" |
| Adjust fire | bracketing, one round per correction; standard: fire for effect within 6 rounds, landing within 50 m | 2 observed adjust rounds, 50 m → 12 m scatter | US Army CTT task 061-283-6003 (armystudyguide); FM 6-30 *Observed Fire* |
| Unobserved fire | possible (map data) but adjusting needs eyes on the target | allowed, never improves (stays at first-round scatter) | FM 6-30 |
| Mortar time of flight | tens of seconds (high angle, slow); its length is why counter-battery radar finds mortars | 6 s + 3 s/km (≈ 8–9 s on map 01): **fun first** | Australian Army 81 mm F2 page |
| Lying vs standing under shellfire | relative risk standing 1, lying ~1/3, open trench 1/15–1/50; "10 of 10 standing hit, 6 of 10 prone, 1 in foxholes" | pinned (flat) 0.35, halted 0.6, moving 1.0 | WWII British estimates and US *Basic Field Manual*, as quoted by Lone Sentry "Hasty field fortifications" and militaryanalysis.blogspot.com "Dig it" (secondary sources; the shape is consistent) |
| Overhead cover | the big protector against airbursts and near misses; ground bursts are mostly stopped by depth and posture | not in M1 (no trenches, building cells impassable) | as above |

Real mortar sections have two or three tubes; we fire one per squad so the section stays one order.
Real missions take minutes from call to fire for effect; ours take ~30 s. Both bent for fun and are
called out in the design page.

## 2. How other games do it
- **Company of Heroes** (Relic, 2006; *CoH 2/3*): mortar teams auto-fire at targets in sight and take a
  ground-attack order for barrages; the first rounds scatter and later ones tighten; off-map artillery is a
  call-in with a visible warning. Lesson kept: ranging in is readable, and a warning before the barrage
  lands gives a counter-play window. Lesson left for later: auto-fire (we keep mortars on orders in M1).
- **Close Combat** (Atomic Games): off-map mortar and artillery called by a forward observer on a point it
  can see, with long delays. Lesson kept: observed fire is the accurate kind.
- **Combat Mission** (Battlefront): full call-for-fire with spotters, line of sight to the aim point, delay
  that shrinks with observer quality, adjust and fire-for-effect phases. Too deep for M1; our
  "observed = some friendly can see P within spot range" is the one-line version.
- **Steel Division / WARNO** (Eugen): on-map artillery with min range, aim time and scatter ellipses
  elongated along the line of fire. Lesson kept: a min range, and range error larger than deflection
  (`deflection_ratio` 0.5).

## 3. Design choices and why
1. **Scatter as a triangular distribution per axis** (sum of two uniforms). It needs no trig, no square
   root beyond the line-of-fire normalisation (IEEE `sqrt` is exact), and a fixed number of draws, so it
   is deterministic on every platform (ADR-0003). It is peaked like a real dispersion pattern; a uniform
   disc would put as many rounds at the edge as at the middle.
2. **Rounds are sim state from launch to impact.** The impact point is fixed at launch, the effect uses
   positions at landing: moving out of the beaten zone works, and squads learn to keep moving under
   fire. The HUD can warn honestly because the sim knows where the round will land.
3. **One blast rule for every HE delivery.** Mortars, rockets, tank HE and grenade launchers differ in
   how the impact point is chosen (indirect scatter vs direct scatter from the shooter), not in what
   happens at the impact. Fewer rules, one test set.
4. **Blast reuses directional cover.** `coverAgainst(soldier cell, impact cell)` is the built function; a
   wall between the man and the burst shields him, a wall behind him does not. This makes mortars the
   answer to walls in a way the player can read: walls protect only against rounds landing on the
   enemy's side.
5. **Direct hits only on vehicles.** Artillery against armour works by near-direct hits on the thin roof;
   anything close shakes the crew. That falls straight out of the designed vehicle damage
   (`vehicles.md` §8: facing `top`, penetration roll, `shaken`).
6. **Unlimited ammunition, a sheaf per mission.** No logistics in M1; `mission_rounds` stops a mission
   being an endless barrage and gives the player a natural "fire again?" decision.
7. **Map 01 keeps artillery out by min range.** Real guns sit kilometres back; off-map support is the
   right shape for them and comes later.

## 4. Sources
- FAS, *M252 81mm Medium Weight Mortar*: https://man.fas.org/dod-101/sys/land/m252.htm
- FAS, *M821 81mm HE*: https://man.fas.org/dod-101/sys/land/m821.htm
- US Army, *Weapon Systems Handbook 2012/2013* (mortar entries):
  https://man.fas.org/dod-101/sys/land/wsh2012/250.pdf, https://man.fas.org/dod-101/sys/land/wsh2013/246.pdf
- Wikipedia, *M252 mortar*: https://en.wikipedia.org/wiki/M252_mortar
- Australian Army, *81 millimetre F2 mortar*: https://army.gov.au/equipment/support-weapons/81-millimetre-f2-mortar
- US Army CTT, *Adjust Indirect Fire*: https://armystudyguide.com/content/SMCT_CTT_Tasks/Skill_Levels_2_4/0612836003-sl2-adjust-ind.shtml
- US Army FM 6-30, *Tactics, Techniques and Procedures for Observed Fire*: https://www.globalsecurity.org/military/library/policy/army/fm/6-30/f630_6.htm
- Lone Sentry, *Hasty Field Fortifications*: https://www.lonesentry.com/blog/hasty-field-fortifications.html
- Military Analysis blog, *Dig it* (quotes WWII relative-risk estimates): https://militaryanalysis.blogspot.com/2012/11/dig-it.html
