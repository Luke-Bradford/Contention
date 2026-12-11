# 37. Destruction: why each number (for `docs/design/destruction.md`, #610)

*Background for the destruction rules. Where a number is a design choice rather than a measured fact, it says
so. Figures quoted here are orders of magnitude from open military and fire-service literature and common
field experience, not lab data; the game rounds them to a few readable states (fun first).*

## 1. The model: points, a few states, model swaps
- Research 02 §4.3 (engine spike) already set the rule for buildings: state-swapped models are the truth,
  physics debris is cosmetic. Destruction applies the same rule to everything: a target holds integer
  points, fixed thresholds pick a state, a state picks a row of numbers and a mesh. No runtime physics on
  anything with a rule; deterministic by construction (no RNG at all).
- One **matrix** (weapon × scenery class) is where balance lives: the PO's direction of 2026-12-10 asks for
  "every weapon has a defined effect on every scenery class", and a table is the shortest honest way to say
  that a rifle does nothing to a wall and a 155 mm shell does something to everything.
- **Hit and near.** HE effects fall off steeply with distance. The game already has two radii per blast: the
  `vehicle_hit_m` at which a blast counts as hitting a vehicle, and the lethal `inner_m`
  (`indirect-fire.md` §5). Full points inside the first and half inside the second reuse them, so a mortar
  bomb that would knock out a jeep also wrecks a parked car, and one that only showers it with fragments
  shoots it up.
- **Splash in cells.** Lines, woods and ground are per-cell. A cell ring of 0, 1 or 2 cells by weapon size
  (81 mm 0, 120 mm and 122 mm rockets 1, 152/155 mm 2) follows the blast's inner radius (3, 5, 8 m).

## 2. Cars
- **Cover:** the engine block and wheel hubs stop rifle and GPMG rounds; doors and glass do not (US Army urban
  operations doctrine, FM 3-06.11, and common police training: "a car door is concealment, the engine block is
  cover"). `props.md` already gives a car heavy cover for that reason.
- **Fire:** a burning passenger car is fully involved in a few minutes and burns for roughly 20–40 minutes
  (fire-service guidance on vehicle fires). Rifle bullets rarely ignite one; incendiary and tracer rounds,
  sustained heavy MG fire, HE and fragments do. *Design:* 60 points (60 struck rifle rounds, 20 GPMG, 9 HMG,
  6 rounds of 30 mm) let sustained fire burn a car; burning lasts 120 s, not 30 minutes, so the cover is lost
  for one phase of a fight and the car is a husk afterwards.
- **Husk:** a burnt-out car keeps its engine block and chassis (still heavy cover), loses glass, seats and
  trim (see-through cabin: opacity 0.3).
- **Crushing:** main battle tanks (40–70 t) drive over cars routinely in demonstrations and in war; the car is
  flattened to well under a metre. A crushed car stops being cover.
- **Flipping:** heavy shells (152/155 mm, 122 mm rockets) landing within a few metres overturn cars; 81 mm
  bombs and tank HE do not (much smaller charges). *Design:* `flip_points` 100 picks exactly the heavy rows.

## 3. Ground and craters
- A 155 mm HE shell in soft ground leaves a crater of roughly 3–5 m across and 1–1.5 m deep; an 81 mm bomb
  roughly 1–1.5 m across and a few tens of centimetres deep (field manuals on crater analysis; WWI and WWII
  photographs). Big craters were used as fighting positions throughout both world wars.
- *Design:* two states. A small crater (≥ 8 points: one 81 mm bomb, one tank HE round) is light cover; a large
  one (≥ 40: one 152/155 mm or 122 mm, or several small ones in one cell) is heavy cover. Wheels slow down
  (×1.5, ×3.0); tracks hardly (×1.1, ×1.3). A crater protects only the man in it (terrain rule of
  `combat.md` §3.1). Grenades (40 mm) make no crater: a scorch mark.

## 4. Hay, sheds, woodpiles, fences
- Hay ignites easily and burns for hours; a stack is a well-known fire hazard. Any blast close by sets it
  alight (`burning` at 10 points: the half-points of any HE near it). *Design:* 300 s, then an ash patch.
- Garden sheds are boards and tin: fragments hole them, a direct hit or a tank flattens them.
- A stacked woodpile stops bullets (dense wood), and a direct hit or a tank scatters it into a low heap that
  is still something to lie behind (light cover).
- Garden fences fall to any blast that lands on them (10 points) and to anything driving through.

## 5. Walls and hedges
- Field walls (dry-stone or mortared, ~1.2 m) are knocked through by tank HE and by heavier artillery at a
  direct hit; small mortars chip them. Tanks push through them.
- Field hedges are pushed through by tanks. Normandy's bocage was different: earth banks with hedges on top
  stopped tanks until the "hedgerow cutters" (welded prongs) let them bulldoze through. Our `hedge` is the
  ordinary field hedge (tracked ×2.0 since #73), so a tank crossing one is normal, and leaves a gap.
- *Design:* walls holed (light cover) at 20 points, rubble at 60; hedges thinned at 20 (see-through 0.5),
  gapped at 60. HE-made holes are one cell (2 m) and keep wheels out; a tank's crossing or an engineer's charge
  makes the 3-cell (6 m) vehicle lane, `engineers.md` §7.

## 6. Woods
- Shelled woods lose their crowns first: tree bursts strip branches and tops, which is what made the Hürtgen
  Forest (1944) and the Somme woods (1916) so deadly and later so open: stumps and fallen trunks, long views.
- *Design:* `stripped` (20 points: two 81 mm bombs, one tank HE round, one 120 mm bomb) halves the wood's
  opacity per metre and concealment and slows men (fallen branches); `felled` (80: two 155 mm hits in one
  place) gives heavy cover among the trunks, very slow going, almost no screen. Tanks driving through strip
  their lane.
- Tree bursts (shells bursting in the crowns, more dangerous to men in woods) are a real and important effect;
  left for later (§18 of the design).

## 7. Buildings
- Built rules (`buildings.md` §19, research 26): HE wears a house down in states. This page adds where it is
  hit (faces) and which half falls, and makes struck rounds count: heavy MGs and autocannon do penetrate brick
  and chip it away; rockets and missiles blow holes.
- One 120 mm HE round blows a hole in a brick house; levelling one with tank fire takes many more rounds than
  the game's seven. *Fun first:* "take out the strongpoint" has to be a decision measured in a minute of tank
  fire or three engineer charges, not a quarter of an hour.
- **Charges:** a real demolition of a house with prepared charges is an engineer task measured in tens of
  kilograms; a breaching charge (the game's `breach_charge`) only opens a wall. *Design:* 60 points a charge
  (was 30) so that one engineer squad's three charges bring down a village house (SP 126–168 then; 144–180 on #667's outlines): the deliberate,
  close-range way to demolish a fortified building, at the price of putting a squad against its wall.

## 8. Performance (what the engine side needs)
- The frame budget of #222 (60 fps on the 2080 Ti) and research 04 (`04-combat-vfx-weather-audio.md`): one HISM per (asset, state), instances moved between them on a
  state change, same transform. Static meshes with shared pivots make the swap a pure instance move.
- Chaos rigid bodies are expensive at RTS scale; they are kept to cosmetic debris with a cap and frozen to
  static meshes after a few seconds.
