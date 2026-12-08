# 35. Engineer breaching (#326)

Background for `docs/design/engineers.md`. What engineers do in a fight like the slice's, what players of
other games expect of them, and why each number in `combat_rules.json` → `breach` is what it is.

## 1. The question
The slice gives each side a combat engineer section (`slice.md` §2) whose `breach_charge` never fires
(`he.not_yet`), so they are a rifle squad with one man short. #326 asks for the smallest engineer job that
makes them worth taking, realistic and fun.

What the map already does (checked on main before the design):
- Infantry cross walls (foot ×3.0) and hedges (×4.0) already (`features.csv`). A breach saves them seconds,
  not routes.
- **Wheeled vehicles cross neither** (×0); tracked ones cross at ×2.0–2.5. On map 01 the only wheeled
  crossings of the y 300 hedge line and the walls are where roads and tracks cut gaps (`maps.md` §3). With
  transport (#324) putting squads in wheeled APCs, the gaps become the routes.
- Hedges block sight (opacity 1.0 with a 2-cell peek); walls are heavy cover (`combat.md` §1.2, §3).
- Buildings have a door on every free cell along their walls (`buildings.md` §1), so "a hole to get in"
  changes nothing for `Garrison`. Building damage (#267, built #295) is the natural place for a charge on a
  house: §19.3 already says the breaching charge "joins when it is built".

So the job is: **open a vehicle lane or a firing line, and attack a held house.**

## 2. Real engineers (realism)
- **Normandy, 1944.** The bocage stopped tanks; US engineers blew gaps with charges placed in holes dug in
  the hedgerow banks. Accounts agree on three things: it took a lot of explosive per gap, the explosive ran
  out long before the hedgerows did, and the blasts told the Germans where the tanks would come through, so
  the gap drew fire. The Culin hedgerow cutter replaced most of it within weeks. Sources: the Combat
  Studies Institute study of bocage fighting (ibiblio HyperWar `CSI-Bocage`); the US Army Armor School
  monograph by CPT Charles Folsom (Armor papers); the National WWII Museum and American Rifleman (25 July
  1944) accounts. → **few charges per squad (3), one gap a charge, the gap a lane not a missing wall.**
- **Breaching drills.** A breach is a set-piece: a support element suppresses, one or two men place the
  charge while the rest wait in cover, everyone stands back, the charge fires, the assault goes through.
  The engineer at the wall is the exposed man. → **one placer, the squad waits nearby; placing stops when he
  is pinned; the squad runs back before the fuse.**
- **Gap width.** A vehicle lane through an obstacle is a single-vehicle width plus margin; map 01's own rule
  for vehicle gaps (`maps.md` Gateways, #155) is at least 3 cells, 6 m. → **gap = 3 cells across a line.**
- **Charges against buildings.** Assault engineers' classic job is the strongpoint: a charge against the
  wall of a held house (WWII pioneers' satchel and pole charges; modern wall-breaching charges to make an
  entry). It wounds and stuns the men inside and damages the structure; it rarely brings a house down.
  → **a charge is an HE burst *in* the building (`he_inside`) plus damage points worth a state on a small
  house; never a demolition.**

No figures for explosive weights or blast distances are used or needed: the blast reuses the game's HE
model (`indirect-fire.md` §5) with game numbers chosen for play (§4).

## 3. What players expect (fun)
- **Company of Heroes:** engineers/pioneers are the utility unit: they cut wire, build and clear, and the
  assault variants carry demolitions for buildings. Players read them as "the unit that opens the way".
- **Steel Division / Warno:** engineers are assault infantry with short-range demolitions, strong against
  buildings and forests, weak in the open.
- ADC's faction pitch is "breach with engineers" (`factions.md`). A charge the player times (placing,
  fuse, run back) gives the player a small set-piece of their own.

## 4. The numbers
| Key | Value | Why |
| --- | --- | --- |
| `charges` | 3 | enough for one plan (a lane plus a house, or three lanes), too few to remodel the map; a "one-squad, one-plan" budget. Normandy: explosives ran out first |
| `place_s` | 15 | long enough that placing under an enemy's nose is a decision; short enough to use in a fight. A drill in a training video is quicker; under fire, with a prepared charge, tens of seconds is plausible. Fun first |
| `fuse_s` | 15 | the squad runs 20 m back at the fast pace well inside it, so a squad that obeys never hurts itself; the enemy gets a moment (fog: the countdown is not shown to him) |
| `reach_m` | 2.5 | a man walking to a cell centre gets within it (the garrison door uses 2.0) |
| `standoff_m` | 20 | well beyond `outer_m` 8 so a halted squad around S, a few metres deep, is safe |
| `give_up_s` | 45 | three times `place_s`: a placer pinned for half a minute will not finish; the order ends and the AI can move on |
| `inner_m` / `outer_m` | 2 / 8 | a man-portable charge on a wall is deadly next to it and harmless at a house-width; between `agl_40` (1 / 6) and `mortar_81` (3 / 18) |
| `supp_radius_m` | 25 | everyone in the street hears it; `weapons.csv` suppression 10 keeps it a jolt, not a pin |
| `vehicle_hit_m` | 1 | a vehicle parked against the wall |
| `building_points` | 30 | one charge = a village house `light` (SP 126–150, state 1 at 15 %), two = `structural`; the 120 mm tank round is 20, a 152/155 hit 45. Two charges and a minute next to the wall is worth about a tank's minute of HE (`buildings.md` §19.12) |
| `gap_half_cells` | 1 | 3 cells across a straight line = the 6 m vehicle-gap rule |
| `breach_max_m` (AI) | 150 | the engineers go for a house near them in the assault, not across the map |

## 5. Rejected
- **A hole as a new door.** Doors are everywhere already (§1); door data in maps is later work.
- **The charge as a thrown weapon** (a `he` direct-fire weapon with 50 m range, as the `weapons.csv` row
  suggests): it would make engineers grenadiers, fire automatically at any target (first-weapon and
  targeting rules) and could not open gaps. A placed charge needs its own order.
- **Charges per man** (the charge carrier holds them): his death would remove the squad's whole job; per
  squad is simpler and fairer.
- **Removing whole walls or hedges**: too strong, and unrealistic per charge.
- **AI breaching hedges for vehicles**: needs route analysis (where would a gap help?) that the commander
  does not do (`opponent-ai.md` §3.3). Later.
- **A wire or mine obstacle in v1**: needs an obstacle feature, detection and a clearing order; it is the
  engineers' second job and its own issue (`engineers.md` §17).
